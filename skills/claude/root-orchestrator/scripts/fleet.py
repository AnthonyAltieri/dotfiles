#!/usr/bin/env python3
"""Read-only view of the spawn-orchestrator sessions on this machine.

Every source is a file the user's own sessions already write, so building the
view costs no model tokens:
- ~/.cache/claude-sessions/<sessionId>.json: per-session state from the
  session_state.py hook (status, the question or permission prompt waiting on
  the user, orchestrator role, dispatched workers, and Haiku's verdict on the
  last message of each orchestrator turn: needs the user, waiting, or done).
- ~/.claude/sessions/<pid>.json: the live session registry (name, process, status).
- Worker files: turn.json, beat.json, pid, exit_code and event timestamps for Codex workers and
  ~/.claude/projects/*/<sessionId>/subagents/*.jsonl for Opus workers.
- ~/.cache/spawn-orchestrator/<run>/run.json, when an orchestrator keeps one:
  the settled flag and its run directory only. Worker health comes from the
  turn files because issue states can lag.

Subcommands:
  whoami    print this session's name; exit 2 unless the user named it
  snapshot  render the fleet as a markdown table or JSON
  watch     print one line per health change, forever, and report each
            orchestrator's health to this session's terminal as an OSC 7501
            program status record; a re-armed watch resumes from what the last
            one reported; it also runs any polls the repository declares in
            .claude/root-orchestrator.toml and prints a poll's result when it changes
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

# Both skills are installed side by side. Use the same turn reader as codex_worker.py.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "spawn-orchestrator" / "scripts"))
from run_state import WORKER_SILENT_AFTER, pid_alive, read_turn, worker_issue

SESSIONS_DIR = Path.home() / ".claude" / "sessions"
PROJECTS_DIR = Path.home() / ".claude" / "projects"
STATE_DIR = Path.home() / ".cache" / "claude-sessions"
RUNS_DIR = Path.home() / ".cache" / "spawn-orchestrator"
WATCH_DIR = Path.home() / ".cache" / "root-orchestrator"
POLL_CONFIG = Path(".claude") / "root-orchestrator.toml"
POLL_OUTPUT_LINES = 20

STALL_AFTER = 20 * 60
HUNG_AFTER = 20 * 60
NEEDS_ALERT_AFTER = 10 * 60
GONE_VISIBLE_FOR = 12 * 3600
SHOWN_AFTER_ENDING = 3600  # dead and done rows leave the table an hour after they change; the watch keeps them
RECENT_WINDOW = 2 * 3600
PACE_HISTORY = 7 * 86400
PACE_MIN_SAMPLES = 3
SLOW_RATIO = 2.0
PACE_TREND_RATIO = 1.5
WORKER_COMMAND_AFTER = 90 * 60

GROUP_ORDER = ("dead", "dead-worker", "hung", "needs-you", "stalled", "ok", "settled")
GROUP_TITLES = {"dead": "dead", "dead-worker": "dead worker", "hung": "hung", "needs-you": "needs you",
                "stalled": "stalled", "ok": "ok", "settled": "done"}
COLUMNS = ("Health", "Orchestrator", "Running", "Last finished", "Pace", "Note")
# OSC 7501 program status (https://www.superlogical.com/rex/docs/build/program-status): what each health tells the terminal.
STATUS_STATES = {"dead": "error", "dead-worker": "error", "hung": "blocked", "needs-you": "blocked", "stalled": "blocked", "ok": "working",
                 "settled": "done"}
STATUS_MSG_LIMIT = 2048


@dataclass(frozen=True)
class Session:
    """A live registry entry."""

    name: str
    session_id: str
    cwd: str
    alive: bool
    busy: bool
    status_at: float | None
    named_by_user: bool
    transcript_mtime: float | None
    subagent_mtime: float | None


@dataclass(frozen=True)
class Waiting:
    kind: str  # question | permission
    text: str
    since: float


@dataclass(frozen=True)
class Triage:
    verdict: str  # pending | you | wait | done | failed
    summary: str
    since: float


@dataclass(frozen=True)
class Hooked:
    """What the session_state.py hook recorded for one session."""

    session_id: str
    name: str
    cwd: str
    status: str  # busy | idle | ended, or "" before the hook has seen a turn start or end
    status_at: float | None
    waiting: Waiting | None
    orchestrator: bool
    codex_dirs: tuple[str, ...]
    opus_running: int
    opus_done: int
    updated_at: float
    opus_jobs: tuple[Job, ...] = ()
    background_tasks: int = 0
    triage: Triage | None = None


@dataclass(frozen=True)
class Run:
    """The optional run.json an orchestrator keeps."""

    run_id: str
    session_name: str
    repo_path: str
    settled: bool
    updated_at: float | None


@dataclass(frozen=True)
class Job:
    """One worker's timing: when it started, finished (None while running), and last wrote output."""

    key: str
    started: float
    ended: float | None = None
    active_at: float | None = None
    inflight_cmd_since: float | None = None


@dataclass(frozen=True)
class Workers:
    running: int = 0
    done: int = 0
    jobs: tuple[Job, ...] = ()
    orphans: tuple[str, ...] = ()

    @property
    def orphaned(self) -> int:
        return len(self.orphans)


@dataclass(frozen=True)
class View:
    name: str
    session: Session | None
    hooked: Hooked | None
    run: Run | None
    workers: Workers = field(default_factory=Workers)


@dataclass(frozen=True)
class Health:
    state: str
    detail: str
    alert: bool = False


# ---- pure logic -------------------------------------------------------------


def age(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 48 * 3600:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def latest(*stamps: float | None) -> float | None:
    present = [s for s in stamps if s is not None]
    return max(present) if present else None


def worker_stall(jobs: Iterable[Job], now: float) -> str | None:
    overdue = []
    for job in jobs:
        if job.ended is not None:
            continue
        if job.inflight_cmd_since is not None:
            elapsed = now - job.inflight_cmd_since
            if elapsed > WORKER_COMMAND_AFTER:
                overdue.append((elapsed, f"{job.key} command in flight {duration(elapsed)}"))
        elif job.active_at is not None and now - job.active_at > WORKER_SILENT_AFTER:
            elapsed = now - job.active_at
            overdue.append((elapsed, f"{job.key} silent {age(elapsed)}"))
    return max(overdue)[1] if overdue else None


def classify(view: View, now: float) -> Health:
    s, h, run, w = view.session, view.hooked, view.run, view.workers
    if run is not None and run.settled:
        return Health("settled", f"settled {age(now - (run.updated_at or now))} ago")
    if (h is not None and h.status == "ended") or s is None or not s.alive:
        last = latest(h.updated_at if h else None, s.status_at if s else None, run.updated_at if run else None)
        return Health("dead", f"session gone · last seen {age(now - (last or now))} ago", alert=True)
    if w.orphaned:
        return Health("dead-worker", f"{w.orphaned} orphaned: {', '.join(w.orphans)}", alert=True)
    stall = worker_stall(w.jobs, now)
    if stall:
        return Health("stalled", stall, alert=True)
    if h is not None and h.waiting is not None:
        what = "question" if h.waiting.kind == "question" else "permission"
        open_for = now - h.waiting.since
        return Health("needs-you", f"{what}: {h.waiting.text} · {age(open_for)}", alert=open_for > NEEDS_ALERT_AFTER)
    t = h.triage if h is not None and h.status == "idle" else None
    if t is not None and t.verdict == "you":
        open_for = now - t.since
        return Health("needs-you", f"{t.summary} · {age(open_for)}", alert=open_for > NEEDS_ALERT_AFTER)
    if t is not None and t.verdict == "done" and not w.running and not h.background_tasks:
        return Health("settled", f"finished: {t.summary} · {age(now - t.since)} ago")
    if t is not None and t.verdict in ("wait", "done"):
        return Health("ok", f"waiting: {t.summary}")
    # A session that loaded the hook mid-turn has no status yet; the registry knows.
    known = h is not None and h.status in ("busy", "idle")
    busy = h.status == "busy" if known else s.busy
    if busy and s.transcript_mtime is not None and now - s.transcript_mtime > HUNG_AFTER and not w.running:
        return Health("hung", f"busy but silent for {age(now - s.transcript_mtime)}", alert=True)
    idle_since = (h.status_at if known else s.status_at) or now
    quiet_since = latest(idle_since, s.subagent_mtime)
    if not busy and not w.running and now - (quiet_since or now) > STALL_AFTER:
        return Health("stalled", f"idle, nothing running for {age(now - (quiet_since or now))}", alert=True)
    note = "working" if busy else f"waiting on {w.running} worker{'s' if w.running != 1 else ''}" if w.running else "idle"
    return Health("ok", note)


def last_finished(jobs: Iterable[Job], now: float) -> str:
    """How long since a worker last finished, and how many finished in the last two hours."""
    ended = [j.ended for j in jobs if j.ended is not None]
    if not ended:
        return "—"
    recent = sum(1 for e in ended if now - e < RECENT_WINDOW)
    return f"{age(now - max(ended))} ago ({recent} in {RECENT_WINDOW // 3600}h)"


def duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 48 * 3600:
        return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"
    return f"{seconds // 86400}d"


def median(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def pace(jobs: Iterable[Job], now: float) -> str:
    """How this orchestrator's workers compare with its own usual worker time, worst news first:
    a silent running worker, a running worker at least twice the usual, then whether the workers
    that finished in the last two hours were faster or slower than usual."""
    jobs = list(jobs)
    running = [j for j in jobs if j.ended is None]
    stall = worker_stall(running, now)
    if stall:
        return stall
    finished = [j for j in jobs if j.ended is not None and now - j.ended < PACE_HISTORY]
    earlier = [j.ended - j.started for j in finished if now - j.ended >= RECENT_WINDOW]
    if len(earlier) < PACE_MIN_SAMPLES:
        return "—"
    usual = max(median(earlier), 60)
    if running:
        j = min(running, key=lambda j: j.started)
        if (now - j.started) / usual >= SLOW_RATIO:
            return f"{j.key} running {duration(now - j.started)} (usually {duration(usual)})"
    recent = [j.ended - j.started for j in finished if now - j.ended < RECENT_WINDOW]
    if recent:
        took = median(recent)
        trend = "faster" if took * PACE_TREND_RATIO <= usual else "slower" if took >= usual * PACE_TREND_RATIO else None
        if trend:
            return f"{trend}: last {len(recent)} took ~{duration(took)} (usually {duration(usual)})"
    return "on pace" if running or recent else "—"


def ended_at(view: View, health: Health) -> float | None:
    """When a dead or done orchestrator last changed, for hiding it from the table."""
    h, s, run = view.hooked, view.session, view.run
    if health.state == "dead":
        return latest(h.updated_at if h else None, s.status_at if s else None, run.updated_at if run else None)
    if health.state == "settled":
        return run.updated_at if run is not None and run.settled else (h.triage.since if h and h.triage else None)
    return None


def transitions(previous: dict[str, Health], current: dict[str, Health]) -> list[str]:
    lines = []
    for name, health in current.items():
        before = previous.get(name)
        if before is None or before.state != health.state or (health.alert and not before.alert):
            was = before.state if before else "new"
            flag = "⚠ " if health.alert else ""
            lines.append(f"{flag}{name}: {was} → {health.state} · {health.detail}")
    for name in previous.keys() - current.keys():
        lines.append(f"{name}: {previous[name].state} → gone from scope")
    return lines


def shown(views: list[View], now: float) -> list[tuple[View, Health]]:
    """Orchestrators the table shows, most urgent first: dead and done ones drop out an hour after they change."""
    rated = [(v, classify(v, now)) for v in views]
    kept = [(v, h) for v, h in rated if now - (ended_at(v, h) or now) <= SHOWN_AFTER_ENDING]
    return sorted(kept, key=lambda vh: (GROUP_ORDER.index(vh[1].state), vh[0].name))


def rows(views: list[View], now: float) -> list[tuple[Health, list[str]]]:
    """One row of cells per shown orchestrator."""
    out = []
    for v, h in shown(views, now):
        note = h.detail if v.hooked else f"{h.detail} · no hook data yet"
        out.append((h, [GROUP_TITLES[h.state], v.name, str(v.workers.running), last_finished(v.workers.jobs, now),
                        pace(v.workers.jobs, now), note]))
    return out


def title_line(views: list[View], now: float, title: str) -> str:
    hidden = len(views) - len(shown(views, now))
    tail = f" · {hidden} done or dead hidden" if hidden else ""
    return f"{datetime.fromtimestamp(now).strftime('%H:%M')} · {title} · {len(views) - hidden} orchestrators{tail}"


def render_markdown(views: list[View], now: float, title: str) -> str:
    out = [f"**{title_line(views, now, title)}**", "", "| " + " | ".join(COLUMNS) + " |", "|---|---|--:|---|---|---|"]
    for h, cells in rows(views, now):
        if h.alert:
            cells[0] = f"**{cells[0]}**"
        out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    return "\n".join(out)


def status_id(name: str) -> str:
    """The record id for one orchestrator, kept inside the protocol's id grammar."""
    return "fleet/" + (re.sub(r"[^A-Za-z0-9_.+-]", "-", name)[:32] or "-")


def status_text(text: str, limit: int) -> str:
    """Base64 of the text as one control-free line of at most `limit` UTF-8 bytes, as the protocol requires."""
    line = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text).encode()[:limit].decode(errors="ignore")
    return base64.b64encode(line.encode()).decode()


def status_report(name: str, health: Health | None) -> str:
    """One OSC 7501 report for an orchestrator, or a clear when it left scope."""
    if health is None:
        return f"\x1b]7501;state=clear:id={status_id(name)}\x1b\\"
    pairs = [f"state={STATUS_STATES[health.state]}", f"id={status_id(name)}", "app=root-orchestrator"]
    if health.state == "needs-you":
        pairs.append("kind=" + ("permission" if health.detail.startswith("permission:") else "question"))
    pairs += [f"title={status_text(name, 192)}", f"msg={status_text(health.detail, STATUS_MSG_LIMIT)}"]
    return f"\x1b]7501;{':'.join(pairs)}\x1b\\"


# ---- boundary: parse local files ----------------------------------------------


def parse_time(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value) / (1000 if value > 1e11 else 1)
    if isinstance(value, str) and value:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    return None


def parse_hooked(data: dict) -> Hooked:
    waiting = data.get("waiting")
    opus = data.get("opus") or {}
    return Hooked(
        session_id=str(data["sessionId"]),
        name=str(data.get("name") or ""),
        cwd=str(data.get("cwd") or ""),
        status=str(data.get("status") or ""),
        status_at=parse_time(data.get("statusAt")),
        waiting=Waiting(str(waiting.get("kind")), str(waiting.get("text") or ""), float(waiting.get("since") or 0)) if waiting else None,
        orchestrator=bool(data.get("orchestrator")),
        codex_dirs=tuple(str(d) for d in (data.get("codex") or {}).values()),
        opus_running=sum(1 for a in opus.values() if a.get("state") == "running"),
        opus_done=sum(1 for a in opus.values() if a.get("state") == "done"),
        opus_jobs=tuple(Job(str(a.get("key") or ""), float(a["startedAt"]), parse_time(a.get("endedAt")))
                        for a in opus.values() if a.get("startedAt")),
        updated_at=float(data.get("updatedAt") or 0),
        background_tasks=int(data.get("backgroundTasks") or 0),
        triage=parse_triage(data.get("triage")),
    )


def parse_triage(data: object) -> Triage | None:
    if not isinstance(data, dict) or data.get("verdict") not in ("pending", "you", "wait", "done", "failed"):
        return None
    return Triage(str(data["verdict"]), str(data.get("summary") or ""), float(data.get("since") or 0))


def parse_run(path: Path, data: dict, written_at: float | None = None) -> Run:
    return Run(
        run_id=str(data.get("run") or path.parent.name),
        session_name=str(data["sessionName"]),
        repo_path=str(data.get("repoPath", "")),
        settled=bool(data.get("settled", False)),
        updated_at=latest(parse_time(data.get("updatedAt")), written_at),
    )


def newest_mtime(paths: Iterable[Path]) -> float | None:
    stamps = []
    for p in paths:
        try:
            stamps.append(p.stat().st_mtime)
        except OSError:
            continue
    return max(stamps) if stamps else None


def codex_workers(dirs: Iterable[Path]) -> Workers:
    running = done = 0
    jobs = []
    orphans = []
    for d in dirs:
        turn = read_turn(d)
        key = worker_issue(d).name
        if turn.orphaned:
            orphans.append(key)
            continue
        if turn.alive:
            running += 1
        elif turn.ended_at is not None:
            done += 1
        else:
            continue
        started = turn.started_at or turn.last_event_at
        if started is not None:
            jobs.append(Job(key, started, turn.ended_at, turn.last_event_at or started, turn.inflight_cmd_since))
    return Workers(running, done, tuple(jobs), tuple(sorted(orphans)))


def load_sessions(warnings: list[str]) -> dict[str, Session]:
    """Live registry entries keyed by session id."""
    sessions: dict[str, Session] = {}
    for path in sorted(SESSIONS_DIR.glob("*.json")):
        try:
            d = json.loads(path.read_text())
            sid = str(d["sessionId"])
        except (OSError, ValueError, KeyError) as exc:
            warnings.append(f"skipped {path}: {exc}")
            continue
        sessions[sid] = Session(
            name=str(d.get("name") or sid[:8]),
            session_id=sid,
            cwd=str(d.get("cwd", "")),
            alive=pid_alive(d.get("pid")),
            busy=d.get("status") == "busy",
            status_at=parse_time(d.get("statusUpdatedAt")),
            named_by_user=d.get("nameSource") == "user",
            transcript_mtime=newest_mtime(PROJECTS_DIR.glob(f"*/{sid}.jsonl")),
            subagent_mtime=newest_mtime(PROJECTS_DIR.glob(f"*/{sid}/subagents/*.jsonl")),
        )
    return sessions


def load_hooked(warnings: list[str]) -> dict[str, Hooked]:
    hooked: dict[str, Hooked] = {}
    for path in sorted(STATE_DIR.glob("*.json")):
        try:
            h = parse_hooked(json.loads(path.read_text()))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            warnings.append(f"skipped {path}: {exc}")
            continue
        hooked[h.session_id] = h
    return hooked


def load_runs(warnings: list[str]) -> dict[str, Run]:
    """The newest run.json per session name."""
    runs: dict[str, Run] = {}
    for path in sorted(RUNS_DIR.glob("*/run.json")):
        try:
            run = parse_run(path, json.loads(path.read_text()), written_at=path.stat().st_mtime)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            warnings.append(f"skipped {path}: {exc}")
            continue
        current = runs.get(run.session_name)
        if current is None or (run.updated_at or 0) > (current.updated_at or 0):
            runs[run.session_name] = run
    return runs


def repo_root() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return os.getcwd()


def within(path: str, repo: str) -> bool:
    if not path:
        return False
    path, repo = os.path.realpath(path), os.path.realpath(repo)
    return path == repo or path.startswith(repo + os.sep)


def own_session_id() -> str:
    return os.environ.get("CLAUDE_CODE_SESSION_ID", "")


def collect(repo: str, names: list[str], now: float, warnings: list[str]) -> list[View]:
    sessions = load_sessions(warnings)
    hooked = load_hooked(warnings)
    runs = load_runs(warnings)
    by_name: dict[str, View] = {}
    for sid in (set(hooked) | set(sessions)) - {own_session_id()}:
        s, h = sessions.get(sid), hooked.get(sid)
        name = (h.name if h and h.name else None) or (s.name if s else sid[:8])
        run = runs.get(name)
        if names:
            if name not in names:
                continue
        else:
            cwd = (h.cwd if h else "") or (s.cwd if s else "")
            is_orchestrator = (h is not None and h.orchestrator) or run is not None
            if not is_orchestrator or not (within(cwd, repo) or (run is not None and within(run.repo_path, repo))):
                continue
        dirs = {Path(d) for d in (h.codex_dirs if h else ())}
        if run is not None:
            root = RUNS_DIR / run.run_id
            for pattern in ("*/events.jsonl", "*/turn.json", "*/pid", "*/exit_code"):
                dirs.update(p.parent for p in root.glob(pattern))
            dirs.update(root.glob("*/run"))
        codex = codex_workers(dirs)
        workers = Workers(codex.running + (h.opus_running if h else 0), codex.done + (h.opus_done if h else 0),
                          codex.jobs + (h.opus_jobs if h else ()), codex.orphans)
        last = latest(h.updated_at if h else None, s.status_at if s else None, run.updated_at if run else None) or 0
        gone = s is None or not s.alive or (run is not None and run.settled)
        if gone and not names and now - last > GONE_VISIBLE_FOR:
            continue
        current = by_name.get(name)
        if current is None or (s is not None and s.alive):
            by_name[name] = View(name, s, h, run, workers)
    return [by_name[n] for n in sorted(by_name)]


# ---- commands -------------------------------------------------------------------


def cmd_whoami(_: argparse.Namespace) -> int:
    me = load_sessions([]).get(own_session_id())
    if me is None:
        print("unknown: no session registry entry for CLAUDE_CODE_SESSION_ID")
        return 2
    print(f"{me.name} ({'named by user' if me.named_by_user else 'generated name'})")
    return 0 if me.named_by_user else 2


def cmd_snapshot(args: argparse.Namespace) -> int:
    warnings: list[str] = []
    now = time.time()
    repo = args.repo or repo_root()
    views = collect(repo, args.sessions, now, warnings)
    if args.format == "json":
        print(json.dumps([{"name": v.name, **classify(v, now).__dict__} for v in views], indent=2))
    else:
        print(render_markdown(views, now, Path(repo).name))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 0


def watch_state_path(repo: str, sessions: list[str]) -> Path:
    scope = json.dumps([str(Path(repo).resolve()), sorted(sessions)])
    return WATCH_DIR / f"{hashlib.sha256(scope.encode()).hexdigest()[:16]}.json"


def load_seen(path: Path) -> dict[str, Health]:
    """The health the previous watch on this scope last reported, so a re-armed watch repeats nothing."""
    try:
        return {name: Health(**health) for name, health in json.loads(path.read_text()).items()}
    except (OSError, ValueError, TypeError):
        return {}


def save_seen(path: Path, current: dict[str, Health]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({name: health.__dict__ for name, health in current.items()}))
    tmp.replace(path)


def session_terminal() -> Path | None:
    """The terminal of the nearest ancestor that has one: the root Claude Code session's pane.

    The watch runs as a background task with no controlling terminal, so it writes
    its status reports to the session's terminal device directly.
    """
    pid = os.getppid()
    while pid > 1:
        fields = subprocess.run(["ps", "-o", "ppid=,tty=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
        if len(fields) < 2:
            return None
        if fields[1] not in ("??", "?"):
            return Path("/dev") / fields[1]
        pid = int(fields[0])
    return None


def report_status(terminal: Path | None, reports: list[str]) -> None:
    """Write OSC 7501 reports to the terminal; terminals without the protocol ignore them."""
    if terminal is None or not reports:
        return
    try:
        with terminal.open("w") as tty:
            tty.write("".join(reports))
    except OSError as exc:
        print(f"status error: {terminal}: {exc}", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class Poll:
    name: str
    command: tuple[str, ...]
    interval: int
    timeout: int


def load_polls(repo: str) -> list[Poll]:
    """Optional checks the repository declares in .claude/root-orchestrator.toml; no file means no polls."""
    path = Path(repo) / POLL_CONFIG
    if not path.exists():
        return []
    polls = []
    for entry in tomllib.loads(path.read_text()).get("poll", []):
        command = entry.get("command")
        if not (isinstance(command, list) and command and all(isinstance(arg, str) for arg in command)):
            raise ValueError(f"poll {entry.get('name')!r}: command must be a non-empty list of strings")
        polls.append(Poll(str(entry["name"]), tuple(command), int(entry.get("interval", 300)), int(entry.get("timeout", 60))))
    return polls


def run_poll(poll: Poll, repo: str) -> str:
    """A poll's result: its output when it succeeds, "clear" when that is empty, or why it failed."""
    try:
        done = subprocess.run(poll.command, cwd=repo, capture_output=True, text=True, timeout=poll.timeout, check=False)
    except subprocess.TimeoutExpired:
        return f"failed: timed out after {poll.timeout}s"
    except OSError as exc:
        return f"failed: {exc}"
    if done.returncode != 0:
        reason = (done.stderr.strip().splitlines() or [""])[-1]
        return f"failed (exit {done.returncode}): {reason}"
    lines = done.stdout.strip().splitlines()
    if len(lines) > POLL_OUTPUT_LINES:
        lines = lines[:POLL_OUTPUT_LINES] + [f"... {len(lines) - POLL_OUTPUT_LINES} more lines"]
    return "\n".join(lines) or "clear"


def poll_tick(polls: list[Poll], repo: str, seen: dict[str, str], due: dict[str, float], now: float) -> list[str]:
    """Run the polls that are due and return lines only for results that changed since last reported."""
    lines = []
    for poll in polls:
        if now < due.get(poll.name, 0):
            continue
        due[poll.name] = now + poll.interval
        result = run_poll(poll, repo)
        if result != seen.get(poll.name):
            seen[poll.name] = result
            lines += [f"poll {poll.name}: {line}" for line in result.splitlines()]
    return lines


def cmd_watch(args: argparse.Namespace) -> int:
    repo = args.repo or repo_root()
    seen_path = watch_state_path(repo, args.sessions)
    previous = load_seen(seen_path)
    reported: set[str] = set()
    polls_path = seen_path.with_suffix(".polls.json")
    try:
        polls = load_polls(repo)
    except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as exc:
        print(f"poll config error: {exc}", flush=True)
        polls = []
    try:
        poll_seen: dict[str, str] = json.loads(polls_path.read_text())
    except (OSError, ValueError):
        poll_seen = {}
    poll_due: dict[str, float] = {}
    terminal = session_terminal()
    # What the terminal already holds. done and error records stay until the user looks, so a re-armed
    # watch resends only working and blocked ones, which the terminal may have dropped.
    shown_status = {name: h for name, h in previous.items() if STATUS_STATES[h.state] in ("done", "error")}
    while True:
        warnings: list[str] = []
        try:
            now = time.time()
            current = {v.name: classify(v, now) for v in collect(repo, args.sessions, now, warnings)}
            for line in transitions(previous, current):
                print(line, flush=True)
            report_status(terminal, [status_report(name, current.get(name))
                                     for name in sorted(current.keys() | shown_status.keys())
                                     if current.get(name) != shown_status.get(name)])
            shown_status = current
            if current != previous:
                save_seen(seen_path, current)
            previous = current
        except Exception as exc:  # the watch must outlive one bad read
            print(f"fleet error: {exc}", file=sys.stderr, flush=True)
        changed = poll_tick(polls, repo, poll_seen, poll_due, time.time())
        for line in changed:
            print(line, flush=True)
        if changed:
            polls_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = polls_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(poll_seen))
            tmp.replace(polls_path)
        for w in warnings:
            if w not in reported:
                reported.add(w)
                print(f"warning: {w}", flush=True)
        time.sleep(args.interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("whoami").set_defaults(func=cmd_whoami)
    for name, func in (("snapshot", cmd_snapshot), ("watch", cmd_watch)):
        p = sub.add_parser(name)
        p.add_argument("--repo", help="repository the orchestrators work on (default: this checkout)")
        p.add_argument("--sessions", nargs="*", default=[], help="explicit orchestrator session names")
        p.set_defaults(func=func)
    snapshot = sub.choices["snapshot"]
    snapshot.add_argument("--format", choices=("markdown", "json"), default="markdown")
    sub.choices["watch"].add_argument("--interval", type=int, default=60)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
