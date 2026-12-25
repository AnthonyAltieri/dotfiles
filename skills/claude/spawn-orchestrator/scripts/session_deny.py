"""Opt-in local deny list for Claude prompts and Codex worker launches."""

from __future__ import annotations

import fnmatch
import json
import os
import pwd
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO


MAX_JSON_BYTES = 64 * 1024


class SessionRefused(Exception):
    pass


@dataclass(frozen=True)
class DenyList:
    source: Path
    folders: tuple[Path, ...]
    session_names: tuple[str, ...]

    def blocks(self, path: Path) -> bool:
        resolved = path.resolve()
        return any(resolved.is_relative_to(folder) for folder in self.folders)

    def refuse(self, reason: str) -> None:
        raise SessionRefused(
            f"Refused by {self.source}: {reason}. Trading work runs in the agents' account now."
        )


def nonempty_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and "\0" not in value


def read_json(stream: BinaryIO) -> object:
    payload = stream.read(MAX_JSON_BYTES + 1)
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError("JSON input exceeds 64 KiB")
    return json.loads(payload.decode("utf-8"))


def active_deny_list() -> DenyList | None:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    source = config / "dotfiles" / "agent-deny-list.json"
    try:
        try:
            mode = source.lstat().st_mode
        except (FileNotFoundError, NotADirectoryError):
            return None
        # Follow a symlink only after establishing that the list entry exists.
        if stat.S_ISLNK(mode):
            mode = source.stat().st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("expected a regular file")
        with source.open("rb") as stream:
            data = read_json(stream)
        if not isinstance(data, dict) or data.keys() != {"operator", "folders", "session_names"}:
            raise ValueError("expected operator, folders, and session_names")
        operator = data["operator"]
        if not nonempty_text(operator):
            raise ValueError("operator must be a Unix username")
        try:
            operator_uid = pwd.getpwnam(operator).pw_uid
        except KeyError:
            raise ValueError("operator must name an existing Unix account") from None
        for key in ("folders", "session_names"):
            if not isinstance(data[key], list) or not all(map(nonempty_text, data[key])):
                raise ValueError(f"{key} must be an array of nonempty strings")
        folders = []
        for name in data["folders"]:
            folder = Path(name).expanduser() if name.startswith("~/") else Path(name)
            if not folder.is_absolute():
                raise ValueError("folders must be absolute or start with ~/")
            folders.append(folder.resolve())
        if operator_uid != os.geteuid():
            return None
        return DenyList(source, tuple(folders), tuple(data["session_names"]))
    except Exception as exc:
        detail = str(exc) if isinstance(exc, (OSError, ValueError)) else type(exc).__name__
        raise SessionRefused(f"Cannot use deny list {source}: {detail}") from exc


def guard_worker(worktree: Path) -> None:
    deny = active_deny_list()
    if deny is None or not deny.folders:
        return
    try:
        if deny.blocks(worktree):
            deny.refuse("the worktree is in a listed folder")
        # Inspect the repository on disk, not Git overrides inherited from the caller.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        result = subprocess.run(
            ["git", "-C", str(worktree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            env={**env, "LC_ALL": "C"}, capture_output=True, text=True, timeout=3,
        )
        if result.returncode:
            if result.stderr.startswith("fatal: not a git repository"):
                return
            deny.refuse("Git could not identify the repository for this worktree")
        if deny.blocks(Path(result.stdout.rstrip("\n"))):
            deny.refuse("the Git common directory is in a listed folder")
    except SessionRefused:
        raise
    except Exception:
        deny.refuse("could not check the worktree or its Git common directory")


def prompt_hook() -> int:
    try:
        deny = active_deny_list()
        if deny is None:
            return 0
        try:
            event = read_json(sys.stdin.buffer)
            if not isinstance(event, dict) or not nonempty_text(event.get("cwd")):
                raise ValueError("missing working directory")
            cwd = Path(event["cwd"])
            if not cwd.is_absolute():
                raise ValueError("working directory is not absolute")
            title = event.get("session_title")
            if deny.blocks(cwd):
                deny.refuse("the Claude session is in a listed folder")
            if isinstance(title, str) and any(fnmatch.fnmatchcase(title, pat) for pat in deny.session_names):
                deny.refuse("the Claude session title matches a listed pattern")
        except SessionRefused:
            raise
        except Exception:
            deny.refuse("could not check the Claude prompt metadata")
    except SessionRefused as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(prompt_hook())
