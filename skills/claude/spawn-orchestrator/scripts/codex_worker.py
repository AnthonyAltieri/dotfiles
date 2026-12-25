#!/usr/bin/env python3
"""Drive one headless Codex worker for the spawn-orchestrator skill.

One run directory per issue holds everything the orchestrator needs:

  brief.md      the worker's brief (stdin for the first turn)
  events.jsonl  the `codex exec --json` stream, appended across turns
  stderr.log    Codex stderr, appended across turns
  last.md       the final agent message of the most recent turn
  thread_id     the Codex thread id from the first `thread.started` event
  pid           the live codex process id while a turn is running
  turn.json     current turn, wrapper identity and event stream offset
  beat.json     last event and oldest open command in this turn
  exit_code     the exit code of the most recent turn

Subcommands:
  start    launch the first turn and wait for it to exit
  resume   send a follow-up prompt to the same thread and wait
  status   summarize the run from events.jsonl
  denials  list auto-review denials with the reviewer's reason
  stop     interrupt the live turn (SIGINT, then SIGTERM)
  archive  archive the Codex thread

`start` and `resume` block until the codex process exits, so run them
through a background shell and treat their exit as the completion signal.
While a turn runs they report it to the orchestrator's terminal as an OSC 7501
program status record with id `worker/<issue>`: `working`, then `done` or
`error` when the turn ends, so a terminal such as Rex shows each Codex worker
beside the Opus subagents Claude Code reports itself.
Exit codes: 0 turn completed, 1 turn failed or process error, 2 usage,
3 Codex opened a different thread than the one recorded (resume only).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Literal

import run_state
from run_state import pid_alive, read_int

DEFAULT_MODEL = "gpt-6.3-astra"
DEFAULT_EFFORT = "xhigh"
DEFAULT_SERVICE_TIER = "default"
THREAD_MISMATCH_EXIT = 3



@dataclass(frozen=True)
class Containment:
    """Run each turn in its own systemd user scope under `slice`, with optional per-turn limits.

    Opt-in: hosts without systemd (macOS) pass no slice and run turns directly. A capped scope
    stops a runaway command tree, such as a package-manager self-install loop, inside one worker
    instead of starving the host.
    """

    slice: str
    tasks_max: int | None = None
    memory_high: str | None = None
    memory_max: str | None = None


WORKER_STATUSES = ("pr-opened", "merged", "blocked", "failed")

FILESYSTEM_MARKERS = ("operation not permitted", "read-only file system", "permission denied")
NETWORK_MARKERS = (
    "could not resolve host",
    "network is unreachable",
    "connection refused",
    "temporary failure in name resolution",
    "network access",
)


# ---------------------------------------------------------------------------
# Event parsing (pure functions; covered by unit tests)
# ---------------------------------------------------------------------------


def parse_event(line: str) -> dict | None:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict) or not isinstance(event.get("type"), str):
        return None
    if "item" in event and not isinstance(event["item"], dict):
        return None
    return event


def read_events(path: Path, offset: int = 0) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        handle.seek(offset)
        return [event for line in handle if (event := parse_event(line)) is not None]


def split_turns(events: Iterable[dict]) -> list[list[dict]]:
    """Group events by turn. A `thread.started` preamble joins the turn that follows it."""
    turns: list[list[dict]] = []
    current: list[dict] = []
    for event in events:
        if event.get("type") == "turn.started" and has_turn_start(current):
            turns.append(current)
            current = []
        current.append(event)
    if current:
        turns.append(current)
    return turns


def has_turn_start(events: Iterable[dict]) -> bool:
    return any(event.get("type") == "turn.started" for event in events)


def thread_id_from(events: Iterable[dict]) -> str | None:
    for event in events:
        if event.get("type") == "thread.started":
            return event.get("thread_id")
    return None


def thread_matches(event: dict, expected: str | None) -> bool:
    """True unless a `thread.started` event names a different thread than expected."""
    if event.get("type") != "thread.started" or expected is None:
        return True
    return event.get("thread_id") == expected


def last_agent_message(turn: Iterable[dict]) -> str | None:
    text = None
    for event in turn:
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            text = item.get("text")
    return text


def command_items(turn: Iterable[dict]) -> list[dict]:
    items = []
    for event in turn:
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "command_execution":
            items.append(item)
    return items


def strip_shell_wrapper(command: str) -> str:
    match = re.match(r"^/bin/\w+ -lc (['\"])(.*)\1$", command, re.DOTALL)
    return match.group(2) if match else command


def classify_boundary(output: str) -> tuple[str, str]:
    lowered = output.lower()
    for marker in FILESYSTEM_MARKERS:
        if marker in lowered:
            path_match = re.search(r"(?:not permitted|read-only file system|permission denied)[:\s]+(\S+)", lowered)
            detail = f"write outside the worktree: {path_match.group(1)}" if path_match else "write outside the worktree"
            return "filesystem", detail
    for marker in NETWORK_MARKERS:
        if marker in lowered:
            return "network", "outbound network access is disabled in the sandbox"
    return "unknown", output.strip().splitlines()[0] if output.strip() else "no sandbox error captured"


def worker_status_from(text: str | None) -> str | None:
    if not text:
        return None
    first = text.partition("\n")[0].strip()
    if first.startswith("STATUS:"):
        status = first.removeprefix("STATUS:").strip()
        if status in (*WORKER_STATUSES, "review-pass", "review-fail"):
            return status
    for status in WORKER_STATUSES:
        if re.search(rf"\b{re.escape(status)}\b", text):
            return status
    return None


def classify_failure(turn: list[dict]) -> str:
    for event in reversed(turn):
        if event.get("type") not in ("turn.failed", "error"):
            continue
        error = event.get("error") or event
        message = str(error.get("message", "") if isinstance(error, dict) else error).lower()
        if "wrapper-killed" in message:
            return "wrapper-killed"
        if "thread mismatch" in message:
            return "thread-mismatch"
        if "flagged for" in message or "content filter" in message or "content_filter" in message:
            return "content-filter"
        if "usage limit" in message:
            return "usage-limit"
        if "at capacity" in message:
            return "model-capacity"
    return "other"


@dataclass
class Status:
    thread_id: str | None
    state: str
    worker_status: str | None
    turns: int
    last_command: str | None
    denials: int
    exit_code: int | None
    pid: int | None
    reason: str | None = None
    last_event_age: int | None = None
    inflight_cmd_age: int | None = None

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def compute_status(events: list[dict], exit_code: int | None, pid_alive: bool, pid: int | None) -> Status:
    turns = split_turns(events)
    last_turn = turns[-1] if turns else []
    types = [event.get("type") for event in last_turn]
    commands = command_items(last_turn)
    denials = sum(1 for item in commands if item.get("status") == "declined")

    if pid_alive:
        state = "running"
    elif "turn.failed" in types:
        state = "failed"
    elif "turn.completed" in types:
        state = "failed" if exit_code not in (None, 0) else "completed"
    elif "error" in types:
        state = "failed"
    elif has_turn_start(last_turn):
        state = "stopped"
    elif exit_code is not None:
        state = "failed"
    else:
        state = "not-started"

    last_command = strip_shell_wrapper(commands[-1].get("command", "")) if commands else None
    worker_status = worker_status_from(last_agent_message(last_turn))
    failed = state in ("failed", "stopped") or (state == "completed" and worker_status == "failed")
    return Status(
        thread_id=thread_id_from(events),
        state=state,
        worker_status="failed" if failed else worker_status,
        reason=classify_failure(last_turn) if failed else None,
        turns=len(turns),
        last_command=last_command,
        denials=denials,
        exit_code=exit_code,
        pid=pid if pid_alive else None,
    )


@dataclass
class Denial:
    command: str
    boundary: str
    boundary_detail: str
    worker_reason: str | None
    reviewer_reason: str | None
    worker_after: str
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        data = self.__dict__.copy()
        data.pop("extra")
        return data


def rollout_rejections(rollout_lines: Iterable[str]) -> list[dict]:
    """Pair each rejected escalation with the justification the worker gave."""
    justifications: dict[str, str] = {}
    rejections: list[dict] = []
    for raw in rollout_lines:
        try:
            record = json.loads(raw)
        except json.JSONDecodeError:
            continue
        payload = record.get("payload") or {}
        kind = payload.get("type")
        if kind == "custom_tool_call":
            text = payload.get("input") or ""
            if "require_escalated" not in text:
                continue
            match = re.search(r"justification:\s*(?:\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)')", text)
            if match:
                justification = match.group(1) if match.group(1) is not None else match.group(2)
                justifications[payload.get("call_id", "")] = justification.replace('\\"', '"')
        elif kind == "custom_tool_call_output":
            texts = [part.get("text", "") for part in payload.get("output") or [] if isinstance(part, dict)]
            joined = "\n".join(texts)
            if "Rejected(" not in joined:
                continue
            # The reviewer text is a Debug-formatted Rust string inside JSON, so a newline
            # arrives as one or more literal backslashes followed by `n`.
            reason = re.search(r"Reason:\s*(.+?)(?:\\+n|\n|\\+\"|\"\)|$)", joined)
            rejections.append(
                {
                    "call_id": payload.get("call_id", ""),
                    "reason": (reason.group(1) if reason else joined).strip().rstrip("\\").strip(),
                }
            )
    for rejection in rejections:
        rejection["justification"] = justifications.get(rejection["call_id"])
    return rejections


def find_denials(events: list[dict], rollout_lines: Iterable[str]) -> list[Denial]:
    rejections = rollout_rejections(rollout_lines)
    denials: list[Denial] = []
    turns = split_turns(events)
    for turn in turns:
        commands = command_items(turn)
        final_message = last_agent_message(turn) or ""
        for index, item in enumerate(commands):
            if item.get("status") != "declined":
                continue
            command = strip_shell_wrapper(item.get("command", ""))
            boundary, detail = "unknown", "no sandbox error captured"
            for earlier in reversed(commands[:index]):
                if strip_shell_wrapper(earlier.get("command", "")) == command and earlier.get("status") == "failed":
                    boundary, detail = classify_boundary(earlier.get("aggregated_output") or "")
                    break
            rejection = rejections[len(denials)] if len(denials) < len(rejections) else {}
            worker_after = worker_status_from(final_message) or ("continued" if "turn.completed" in [e.get("type") for e in turn] else "still running")
            denials.append(
                Denial(
                    command=command,
                    boundary=boundary,
                    boundary_detail=detail,
                    worker_reason=rejection.get("justification"),
                    reviewer_reason=rejection.get("reason"),
                    worker_after=worker_after,
                )
            )
    return denials


def render_denials(denials: list[Denial], thread_id: str | None, run_dir: Path) -> str:
    if not denials:
        return "No auto-review denials recorded."
    blocks = []
    for denial in denials:
        rows = [
            ("Blocked action", f"`{denial.command}`"),
            ("Boundary", f"{denial.boundary.capitalize()}. {denial.boundary_detail[:1].upper()}{denial.boundary_detail[1:]}"),
            ("Worker's reason", f'"{denial.worker_reason}"' if denial.worker_reason else "not recorded"),
            ("Reviewer's reason", f'"{denial.reviewer_reason}"' if denial.reviewer_reason else "not recorded"),
            ("Worker now", denial.worker_after),
            ("Thread", f"`{thread_id or 'unknown'}` in `{run_dir}`"),
        ]
        table = "| | |\n|---|---|\n" + "\n".join(f"| **{key}** | {value} |" for key, value in rows)
        blocks.append(table)
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# Filesystem and process plumbing
# ---------------------------------------------------------------------------


def run_paths(run_dir: Path) -> dict[str, Path]:
    return {
        "brief": run_dir / "brief.md",
        "events": run_dir / "events.jsonl",
        "stderr": run_dir / "stderr.log",
        "last": run_dir / "last.md",
        "thread": run_dir / "thread_id",
        "pid": run_dir / "pid",
        "exit": run_dir / "exit_code",
        "turn": run_dir / "turn.json",
        "beat": run_dir / "beat.json",
        "worktree": run_dir / "worktree",
    }


def read_text(path: Path) -> str | None:
    return path.read_text(encoding="utf-8").strip() if path.exists() else None


def current_status(run_dir: Path, now: float) -> Status:
    turn = run_state.read_turn(run_dir)
    paths = run_paths(run_dir)
    events = read_events(paths["events"], turn.events_offset)
    status = compute_status(events, turn.exit_code, turn.alive, turn.pid)
    status.thread_id = read_text(paths["thread"]) or status.thread_id
    status.turns = turn.number or status.turns
    if turn.last_event_at is not None:
        status.last_event_age = max(0, int(now - turn.last_event_at))
    if turn.orphaned:
        status.state = "orphaned"
        status.reason = status.worker_status = None
    elif turn.inflight_cmd_since is not None:
        status.inflight_cmd_age = max(0, int(now - turn.inflight_cmd_since))
    elif turn.alive and now - (turn.last_event_at or turn.started_at or now) > run_state.WORKER_SILENT_AFTER:
        status.state = "silent"
    return status


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def rollout_file(thread_id: str | None) -> Path | None:
    if not thread_id:
        return None
    matches: list[Path] = []
    for store in ("sessions", "archived_sessions"):
        root = codex_home() / store
        if root.exists():
            matches.extend(root.rglob(f"rollout-*{thread_id}*.jsonl"))
    return sorted(matches)[-1] if matches else None


def approval_overrides(network: bool) -> list[str]:
    """The `--approve-for-me` triple as -c overrides, valid for both exec and exec resume."""
    return [
        "-c", 'approvals_reviewer="auto_review"',
        "-c", 'approval_policy="on-request"',
        "-c", 'sandbox_mode="workspace-write"',
        "-c", f"sandbox_workspace_write.network_access={'true' if network else 'false'}",
    ]


def model_overrides(model: str, effort: str, service_tier: str) -> list[str]:
    return ["-m", model, "-c", f"model_reasoning_effort={effort}", "-c", f'service_tier="{service_tier}"']


def contained(command: list[str], run_dir: Path, limits: Containment | None, turn: int = 1) -> list[str]:
    """Wrap a turn in its own systemd user scope when containment is configured.

    `systemd-run --scope` execs the command in place, so the spawned process is still codex.
    """
    if limits is None:
        return command
    issue = run_state.worker_issue(run_dir)
    unit = re.sub(r"[^A-Za-z0-9_.-]", "-", f"codex-{issue.parent.name}-{issue.name}-{time.time_ns()}")
    properties = {"TasksMax": limits.tasks_max, "MemoryHigh": limits.memory_high, "MemoryMax": limits.memory_max}
    return [
        "systemd-run", "--user", "--scope", "--quiet", "--collect", f"--slice={limits.slice}", f"--unit={unit}",
        f"--description=codex {issue.parent.name}/{issue.name} turn {turn}",
        *(arg for name, value in properties.items() if value is not None for arg in ("-p", f"{name}={value}")),
        "--", *command,
    ]


def containment_from(args: argparse.Namespace) -> Containment | None:
    """Parse the scope options once; limits without a slice are a usage error."""
    if args.slice is None:
        if any(value is not None for value in (args.tasks_max, args.memory_high, args.memory_max)):
            raise SystemExit("--tasks-max, --memory-high and --memory-max need --slice")
        return None
    return Containment(args.slice, args.tasks_max, args.memory_high, args.memory_max)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def write_metadata(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data) + "\n", encoding="utf-8")
    tmp.replace(path)


def next_turn(paths: dict[str, Path]) -> int:
    previous = run_state.metadata(paths["turn"]).get("turn")
    if previous is None:
        previous = len(split_turns(read_events(paths["events"])))
    return previous + 1


def stream_events(
    lines: Iterable[str], paths: dict[str, Path], expected_thread: str | None, now: Callable[[], datetime]
) -> bool:
    """Append events and publish only timing metadata. Stop on a different thread."""
    commands: dict[str, str] = {}
    with paths["events"].open("a", encoding="utf-8") as events:
        for line in lines:
            events.write(line if line.endswith("\n") else line + "\n")
            events.flush()
            event = parse_event(line)
            if event is None:
                continue
            stamp = now().isoformat()
            kind = event["type"]
            item = event.get("item") or {}
            if item.get("type") == "command_execution":
                key = item.get("id", "")
                if kind == "item.started":
                    commands.setdefault(key, stamp)
                elif kind == "item.completed":
                    commands.pop(key, None)
            write_metadata(paths["beat"], {
                "last_event_at": stamp, "last_type": kind, "inflight_cmd_since": next(iter(commands.values()), None),
            })
            if not thread_matches(event, expected_thread):
                message = f"thread mismatch: expected {expected_thread}, got {event.get('thread_id')}"
                events.write(json.dumps({"type": "error", "message": message}) + "\n")
                return False
            if kind == "thread.started" and expected_thread is None:
                paths["thread"].write_text(event.get("thread_id", ""), encoding="utf-8")
    return True


def record_turn(issue: Path, now: datetime, status: Status | None = None) -> None:
    """A missing or unreadable orchestrator ledger must never block the worker."""
    try:
        if status is None:
            run_state.mark_running(issue.parent, issue.name, "codex", now)
        else:
            run_state.mark_ended(issue.parent, issue.name, status.worker_status, status.reason, now)
    except Exception as exc:
        print(f"run.json not updated: {exc}", file=sys.stderr)


def interrupt_child(process: subprocess.Popen, sig: int) -> None:
    with suppress(ProcessLookupError):
        os.killpg(process.pid, sig)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=5)


def finish_turn(run_dir: Path, number: int, offset: int, code: int, ended: datetime) -> Status:
    """Publish the report before the exit marker, even for a turn with no events."""
    paths = run_paths(run_dir)
    events = read_events(paths["events"], offset)
    status = compute_status(events, code, False, None)
    status.thread_id = read_text(paths["thread"]) or status.thread_id
    status.turns = number
    final = last_agent_message(events) if status.state == "completed" else f"STATUS: failed\nReason: {status.reason}"
    paths["last"].write_text((final or "") + "\n", encoding="utf-8")
    paths["exit"].write_text(str(code), encoding="utf-8")
    paths["pid"].unlink(missing_ok=True)
    record_turn(run_state.worker_issue(run_dir), ended, status)
    return status


class WrapperKilled(Exception):
    pass


def run_turn(
    command: list[str], stdin_path: Path, worktree: Path, run_dir: Path, expected_thread: str | None,
    limits: Containment | None, *, now: Callable[[], datetime] = utc_now, turn_number: int | None = None,
) -> int:
    paths = run_paths(run_dir)
    issue = run_state.worker_issue(run_dir)
    number = turn_number or next_turn(paths)
    offset = paths["events"].stat().st_size if paths["events"].exists() else 0
    started = now()
    process: subprocess.Popen | None = None
    terminal = None
    killed = exit_code = None
    mismatch = False

    def on_signal(signum: int, frame: object) -> None:
        nonlocal killed
        if killed is None:
            killed = signum
            # Let Popen finish so we always own a child we can interrupt.
            if process is not None and exit_code is None:
                raise WrapperKilled

    handlers = {sig: signal.signal(sig, on_signal) for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        for name in ("exit", "last", "beat", "pid"):
            paths[name].unlink(missing_ok=True)
        write_metadata(paths["turn"], {
            "turn": number, "started_at": started.isoformat(), "wrapper_pid": os.getpid(),
            "wrapper_start_ticks": run_state.pid_start_ticks(os.getpid()),
            "events_offset": offset,
        })
        record_turn(issue, started)
        terminal = session_terminal()
        with stdin_path.open("rb") as stdin, paths["stderr"].open("a", encoding="utf-8") as stderr:
            if killed:
                raise WrapperKilled
            process = subprocess.Popen(
                contained(command, run_dir, limits, number),
                stdin=stdin, stdout=subprocess.PIPE, stderr=stderr, cwd=str(worktree),
                text=True, start_new_session=True,
                # Rayon-based tools otherwise use every core. A caller's own value wins.
                env={**os.environ, "RAYON_NUM_THREADS": os.environ.get("RAYON_NUM_THREADS", "4")},
            )
            if killed:
                raise WrapperKilled
            paths["pid"].write_text(str(process.pid), encoding="utf-8")
            report_status(terminal, status_report(issue.name, "working"))
            assert process.stdout is not None
            mismatch = not stream_events(process.stdout, paths, expected_thread, now)
            if not mismatch:
                exit_code = process.wait()
    except WrapperKilled:
        pass
    finally:
        # A second shutdown signal must not interrupt cleanup.
        for sig in handlers:
            signal.signal(sig, signal.SIG_IGN)
        try:
            if process is not None and process.stdout is not None:
                process.stdout.close()
                if exit_code is None:
                    try:
                        interrupt_child(process, signal.SIGTERM if mismatch else signal.SIGINT)
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        print(f"could not interrupt worker {process.pid}: {exc}", file=sys.stderr)
            if killed:
                exit_code = 128 + killed
                with paths["events"].open("a", encoding="utf-8") as events:
                    events.write(json.dumps({"type": "error", "message": "wrapper-killed"}) + "\n")
            elif mismatch:
                exit_code = THREAD_MISMATCH_EXIT
            status = finish_turn(run_dir, number, offset, exit_code if exit_code is not None else 1, now())
            report_status(terminal, worker_report(issue.name, status))
        finally:
            for sig, handler in handlers.items():
                signal.signal(sig, handler)
    print(format_status(status, run_dir))
    if mismatch:
        return THREAD_MISMATCH_EXIT
    return 0 if status.state == "completed" else 1


def status_text(text: str, limit: int) -> str:
    """Base64 of the text as one control-free line of at most `limit` UTF-8 bytes, as the protocol requires."""
    line = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text).encode()[:limit].decode(errors="ignore")
    return base64.b64encode(line.encode()).decode()


def status_report(issue: str, state: Literal["working", "done", "error"], msg: str | None = None) -> str:
    """The OSC 7501 report for one worker (https://www.superlogical.com/rex/docs/build/program-status)."""
    record_id = "worker/" + (re.sub(r"[^A-Za-z0-9_.+-]", "-", issue)[:32] or "-")
    pairs = [f"state={state}", f"id={record_id}", "app=codex", f"title={status_text(issue, 192)}"]
    if msg:
        pairs.append(f"msg={status_text(msg, 2048)}")
    return f"\x1b]7501;{':'.join(pairs)}\x1b\\"

def worker_report(issue: str, status: Status) -> str:
    """The report for a finished turn: `done` with the worker's own status, or `error` when the turn or the worker failed."""
    if status.state == "completed" and status.worker_status != "failed":
        return status_report(issue, "done", status.worker_status or "completed")
    if status.state == "completed":
        return status_report(issue, "error", "worker reported failed")
    return status_report(issue, "error", f"turn {status.state}" + (f" (exit {status.exit_code})" if status.exit_code else ""))


def session_terminal() -> Path | None:
    """The terminal of the nearest ancestor that has one: the orchestrator's pane.

    Turns run from a background shell with no controlling terminal, so reports go to the session's terminal device directly.
    """
    pid = os.getpid()
    while pid > 1:
        fields = subprocess.run(["ps", "-o", "ppid=,tty=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
        if len(fields) < 2:
            return None
        if fields[1] not in ("??", "?"):
            return Path("/dev") / fields[1]
        pid = int(fields[0])
    return None


def report_status(terminal: Path | None, report: str) -> None:
    """Write a status report to the terminal; terminals without the protocol ignore it, and a failure never stops the turn."""
    if terminal is None:
        return
    try:
        with terminal.open("w") as tty:
            tty.write(report)
    except OSError as exc:
        print(f"status not reported: {terminal}: {exc}", file=sys.stderr)


def format_status(status: Status, run_dir: Path) -> str:
    lines = [
        f"thread: {status.thread_id or 'unknown'}",
        f"state: {status.state}" + (f" ({status.worker_status})" if status.worker_status else ""),
        f"turns: {status.turns}",
        f"denials: {status.denials}",
    ]
    if status.last_event_age is not None:
        lines.append(f"last event {status.last_event_age // 60}m ago")
    if status.inflight_cmd_age is not None:
        lines.append(f"in-flight command {status.inflight_cmd_age // 60}m")
    if status.reason:
        lines.append(f"reason: {status.reason}")
    if status.reason == "content-filter":
        lines.append("Reword the brief without security-sounding words and save it to a prompt file. "
                     'Then run codex_worker.py resume --run-dir "$RUN" --prompt /path/to/prompt.md')
    if status.last_command:
        lines.append(f"last command: {status.last_command}")
    if status.exit_code is not None:
        lines.append(f"exit code: {status.exit_code}")
    lines.append(f"run dir: {run_dir}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_start(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    worktree = Path(args.worktree).expanduser().resolve()
    if not worktree.is_dir():
        print(f"worktree does not exist: {worktree}", file=sys.stderr)
        return 2
    run_dir.mkdir(parents=True, exist_ok=True)
    paths = run_paths(run_dir)
    if paths["thread"].exists():
        print(f"run dir already has a thread ({read_text(paths['thread'])}); use resume", file=sys.stderr)
        return 2
    shutil.copyfile(Path(args.brief).expanduser(), paths["brief"])
    paths["worktree"].write_text(str(worktree), encoding="utf-8")
    command = [
        "codex", "exec", "--json",
        "-C", str(worktree),
        *model_overrides(args.model, args.effort, args.service_tier),
        *approval_overrides(not args.no_network),
        "--thread-source", "subagent",
        "-",
    ]
    return run_turn(command, paths["brief"], worktree, run_dir, None, containment_from(args))


def cmd_resume(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    paths = run_paths(run_dir)
    thread_id = read_text(paths["thread"])
    worktree_text = read_text(paths["worktree"])
    if not thread_id or not worktree_text:
        print("run dir has no thread_id or worktree; start first", file=sys.stderr)
        return 2
    if run_state.read_turn(run_dir).alive or pid_alive(read_int(paths["pid"])):
        print("a turn is still running; stop it before resuming", file=sys.stderr)
        return 2
    prompt = Path(args.prompt).expanduser()
    turn_number = next_turn(paths)
    saved_prompt = run_dir / f"prompt-{turn_number}.md"
    shutil.copyfile(prompt, saved_prompt)
    command = [
        "codex", "exec", "resume", thread_id, "--json",
        *model_overrides(args.model, args.effort, args.service_tier),
        *approval_overrides(not args.no_network),
        "-",
    ]
    return run_turn(command, saved_prompt, Path(worktree_text), run_dir, thread_id, containment_from(args), turn_number=turn_number)


def cmd_status(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    status = current_status(run_dir, time.time())
    if args.json:
        print(json.dumps(status.as_dict(), indent=2))
    else:
        print(format_status(status, run_dir))
    return 1 if status.state in ("silent", "orphaned") else 0


def cmd_denials(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    paths = run_paths(run_dir)
    events = read_events(paths["events"])
    thread_id = read_text(paths["thread"]) or thread_id_from(events)
    rollout = rollout_file(thread_id)
    rollout_lines = rollout.read_text(encoding="utf-8").splitlines() if rollout else []
    denials = find_denials(events, rollout_lines)
    if args.json:
        print(json.dumps([denial.as_dict() for denial in denials], indent=2))
    else:
        print(render_denials(denials, thread_id, run_dir))
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    paths = run_paths(run_dir)
    pid = read_int(paths["pid"])
    if not pid_alive(pid):
        print("no live turn")
        return 0
    assert pid is not None
    os.killpg(pid, signal.SIGINT)
    deadline = time.monotonic() + args.grace
    while time.monotonic() < deadline and pid_alive(pid):
        time.sleep(0.2)
    if pid_alive(pid):
        os.killpg(pid, signal.SIGTERM)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and pid_alive(pid):
            time.sleep(0.2)
    print("stopped" if not pid_alive(pid) else f"still alive: pid {pid}")
    return 0 if not pid_alive(pid) else 1


def cmd_archive(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    thread_id = read_text(run_paths(run_dir)["thread"])
    if not thread_id:
        print("run dir has no thread_id", file=sys.stderr)
        return 2
    return subprocess.run(["codex", "archive", thread_id], check=False).returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--run-dir", required=True)

    def add_model(p: argparse.ArgumentParser) -> None:
        p.add_argument("--model", default=DEFAULT_MODEL)
        p.add_argument("--effort", default=DEFAULT_EFFORT)
        p.add_argument("--service-tier", default=DEFAULT_SERVICE_TIER, help="Codex service tier; `default` is the normal tier, `fast` is fast mode")
        p.add_argument("--no-network", action="store_true", help="disable outbound network in the sandbox")
        # Off unless set: a host with systemd sets these per machine, for example in its shell profile.
        env = os.environ.get
        p.add_argument("--slice", default=env("CODEX_WORKER_SLICE"), help="run each turn in a systemd user scope under this slice [$CODEX_WORKER_SLICE]")
        p.add_argument("--tasks-max", type=int, default=env("CODEX_WORKER_TASKS_MAX"), help="scope process and thread cap [$CODEX_WORKER_TASKS_MAX]")
        p.add_argument("--memory-high", default=env("CODEX_WORKER_MEMORY_HIGH"), help="scope memory throttle, e.g. 48G [$CODEX_WORKER_MEMORY_HIGH]")
        p.add_argument("--memory-max", default=env("CODEX_WORKER_MEMORY_MAX"), help="scope memory hard cap, e.g. 64G [$CODEX_WORKER_MEMORY_MAX]")

    start = sub.add_parser("start", help="launch the first turn and wait")
    add_common(start)
    add_model(start)
    start.add_argument("--worktree", required=True)
    start.add_argument("--brief", required=True)
    start.set_defaults(func=cmd_start)

    resume = sub.add_parser("resume", help="send a follow-up prompt and wait")
    add_common(resume)
    add_model(resume)
    resume.add_argument("--prompt", required=True)
    resume.set_defaults(func=cmd_resume)

    status = sub.add_parser("status", help="summarize the run")
    add_common(status)
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    denials = sub.add_parser("denials", help="list auto-review denials")
    add_common(denials)
    denials.add_argument("--json", action="store_true")
    denials.set_defaults(func=cmd_denials)

    stop = sub.add_parser("stop", help="interrupt the live turn")
    add_common(stop)
    stop.add_argument("--grace", type=float, default=10.0)
    stop.set_defaults(func=cmd_stop)

    archive = sub.add_parser("archive", help="archive the Codex thread")
    add_common(archive)
    archive.set_defaults(func=cmd_archive)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
