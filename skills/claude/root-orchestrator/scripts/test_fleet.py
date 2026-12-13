"""Unit tests for fleet.py health classification and change detection."""

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fleet

NOW = 1_800_000_000.0
MIN = 60


def session(**overrides):
    base = dict(name="trading-ui", session_id="s1", cwd="/repo", alive=True, busy=False, status_at=NOW,
                named_by_user=True, transcript_mtime=NOW, subagent_mtime=None)
    return fleet.Session(**{**base, **overrides})


def hooked(**overrides):
    base = dict(session_id="s1", name="trading-ui", cwd="/repo", status="idle", status_at=NOW, waiting=None,
                orchestrator=True, codex_dirs=(), opus_running=0, opus_done=0, updated_at=NOW)
    return fleet.Hooked(**{**base, **overrides})


def view(s=None, h=None, run=None, running=0):
    return fleet.View("trading-ui", s or session(), h, run, fleet.Workers(running, 0))


class ClassifyTests(unittest.TestCase):
    def test_question_waiting_on_the_user_alerts_after_ten_minutes(self):
        fresh = hooked(waiting=fleet.Waiting("question", "Merge now?", NOW - 5 * MIN))
        old = hooked(waiting=fleet.Waiting("question", "Merge now?", NOW - 15 * MIN))
        self.assertEqual(fleet.classify(view(h=fresh), NOW), fleet.Health("needs-you", "question: Merge now? · 5m"))
        self.assertTrue(fleet.classify(view(h=old), NOW).alert)

    def test_parked_turn_triage_decides_needs_you_or_done(self):
        you = hooked(triage=fleet.Triage("you", "Approve merging #2212", NOW - 2 * MIN))
        done = hooked(triage=fleet.Triage("done", "All six issues merged", NOW - 30 * MIN))
        failed = hooked(status_at=NOW - 30 * MIN, triage=fleet.Triage("failed", "timeout", NOW - 30 * MIN))
        self.assertEqual(fleet.classify(view(h=you), NOW), fleet.Health("needs-you", "Approve merging #2212 · 2m"))
        self.assertEqual(fleet.classify(view(h=done), NOW).state, "settled")
        self.assertEqual(fleet.classify(view(h=failed), NOW).state, "stalled")

    def test_waiting_or_monitoring_orchestrator_is_ok_not_done_or_stalled(self):
        wait = hooked(status_at=NOW - 60 * MIN, triage=fleet.Triage("wait", "research data at 05:00Z", NOW - 60 * MIN))
        done_but_monitoring = hooked(background_tasks=1, triage=fleet.Triage("done", "workers done", NOW))
        self.assertEqual(fleet.classify(view(h=wait), NOW), fleet.Health("ok", "waiting: research data at 05:00Z"))
        self.assertEqual(fleet.classify(view(h=done_but_monitoring), NOW).state, "ok")

    def test_idle_session_waiting_on_live_workers_is_not_stalled(self):
        idle = hooked(status_at=NOW - 60 * MIN)
        self.assertEqual(fleet.classify(view(h=idle, running=2), NOW).state, "ok")
        self.assertEqual(fleet.classify(view(h=idle), NOW).state, "stalled")

    def test_busy_session_with_silent_transcript_and_no_workers_is_hung(self):
        s = session(transcript_mtime=NOW - 25 * MIN)
        self.assertEqual(fleet.classify(view(s=s, h=hooked(status="busy")), NOW).state, "hung")

    def test_hook_without_a_status_yet_falls_back_to_the_registry(self):
        s = session(busy=True, transcript_mtime=NOW - 25 * MIN)
        self.assertEqual(fleet.classify(view(s=s, h=hooked(status="", status_at=None)), NOW).state, "hung")

    def test_ended_session_is_dead_but_settled_run_is_done(self):
        run = fleet.Run("r", "trading-ui", "/repo", True, NOW)
        self.assertEqual(fleet.classify(view(h=hooked(status="ended")), NOW).state, "dead")
        self.assertEqual(fleet.classify(view(s=session(alive=False), run=run), NOW).state, "settled")


class StatusTests(unittest.TestCase):
    def test_permission_prompt_reaches_the_terminal_as_a_blocked_permission_record(self):
        report = fleet.status_report("cli identity", fleet.Health("needs-you", "permission: Bash rm -rf\n · 3m"))
        self.assertEqual(report, "\x1b]7501;state=blocked:id=fleet/cli-identity:app=root-orchestrator:kind=permission"
                                 f":title={base64.b64encode(b'cli identity').decode()}"
                                 f":msg={base64.b64encode(b'permission: Bash rm -rf  \xc2\xb7 3m').decode()}\x1b\\")


class VelocityTests(unittest.TestCase):
    HISTORY = [fleet.Job(f"Q-{i}", NOW - 5 * 3600, NOW - 5 * 3600 + 20 * MIN) for i in range(3)]

    def test_pace_flags_a_running_worker_far_past_this_orchestrators_usual_time(self):
        slow = fleet.Job("Q-9", NOW - 70 * MIN, active_at=NOW)
        on_time = fleet.Job("Q-9", NOW - 30 * MIN, active_at=NOW)
        self.assertEqual(fleet.pace(self.HISTORY + [slow], NOW), "Q-9 running 1h10m (usually 20m)")
        self.assertEqual(fleet.pace(self.HISTORY + [on_time], NOW), "on pace")

    def test_pace_compares_workers_finished_in_the_last_two_hours_with_the_usual_time(self):
        fast = [fleet.Job(f"F-{i}", NOW - 20 * MIN, NOW - 10 * MIN) for i in range(2)]
        slow = [fleet.Job("S-1", NOW - 50 * MIN, NOW - 5 * MIN)]
        self.assertEqual(fleet.pace(self.HISTORY + fast, NOW), "faster: last 2 took ~10m (usually 20m)")
        self.assertEqual(fleet.pace(self.HISTORY + slow, NOW), "slower: last 1 took ~45m (usually 20m)")

    def test_running_worker_with_no_output_for_twenty_minutes_is_silent_not_slow(self):
        stuck = fleet.Job("Q-9", NOW - 30 * MIN, active_at=NOW - 25 * MIN)
        self.assertEqual(fleet.pace(self.HISTORY + [stuck], NOW), "Q-9 silent 25m")

    def test_last_finished_reports_the_newest_finish_and_the_recent_count(self):
        jobs = self.HISTORY + [fleet.Job("Q-8", NOW - 30 * MIN, NOW - 12 * MIN)]
        self.assertEqual(fleet.last_finished(jobs, NOW), "12m ago (1 in 2h)")


class RowsTests(unittest.TestCase):
    def test_dead_orchestrator_leaves_the_table_an_hour_after_it_ended(self):
        recent = fleet.View("a", session(alive=False, status_at=NOW - 30 * MIN), hooked(updated_at=NOW - 30 * MIN), None)
        old = fleet.View("b", session(alive=False, status_at=NOW - 2 * 3600), hooked(updated_at=NOW - 2 * 3600), None)
        self.assertEqual([v.name for v, _ in fleet.shown([recent, old], NOW)], ["a"])


class TransitionTests(unittest.TestCase):
    def test_reports_only_changed_states_and_new_alerts(self):
        before = {"a": fleet.Health("ok", "x"), "b": fleet.Health("needs-you", "y"), "c": fleet.Health("ok", "z")}
        after = {"a": fleet.Health("ok", "x2"), "b": fleet.Health("needs-you", "y", alert=True), "c": fleet.Health("stalled", "z")}
        lines = fleet.transitions(before, after)
        self.assertEqual([line.split(":")[0].lstrip("⚠ ") for line in lines], ["b", "c"])


class WatchTests(unittest.TestCase):
    def test_re_armed_watch_repeats_nothing_the_last_one_reported(self):
        # Regression: each re-arm re-announced every alert and woke the root for nothing.
        reported = {"a": fleet.Health("dead", "session gone", alert=True)}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "watch.json"
            fleet.save_seen(path, reported)
            self.assertEqual(fleet.transitions(fleet.load_seen(path), reported), [])


class PollTests(unittest.TestCase):
    def test_poll_reports_a_result_once_and_again_only_when_it_changes(self):
        with tempfile.TemporaryDirectory() as repo:
            out = Path(repo) / "out"
            poll = fleet.Poll("assignments", ("cat", str(out)), interval=60, timeout=5)
            seen, due = {}, {}
            out.write_text("QUANT-1 trading-ui\n")
            first = fleet.poll_tick([poll], repo, seen, due, NOW)
            repeat = fleet.poll_tick([poll], repo, seen, due, NOW + 60)
            out.write_text("")
            cleared = fleet.poll_tick([poll], repo, seen, due, NOW + 120)
        self.assertEqual((first, repeat, cleared),
                         (["poll assignments: QUANT-1 trading-ui"], [], ["poll assignments: clear"]))


class LoadTests(unittest.TestCase):
    def test_dead_pid_and_nested_stale_exit_are_orphans_in_the_fleet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "runs/r"
            nested = run / "Q-2/run"
            nested.mkdir(parents=True)
            (run / "Q-1").mkdir()
            (run / "Q-1/pid").write_text("2147483647")
            (nested / "exit_code").write_text("0")
            os.utime(nested / "exit_code", (1, 1))
            (nested / "turn.json").write_text(json.dumps({"wrapper_pid": os.getpid(), "wrapper_start_ticks": -1}))
            (run / "run.json").write_text(json.dumps({"sessionName": "trading-ui", "repoPath": "/repo"}))
            (root / "sessions").mkdir()
            (root / "sessions/s.json").write_text(json.dumps({"sessionId": "s", "name": "trading-ui", "pid": os.getpid()}))
            with patch.multiple(fleet, SESSIONS_DIR=root / "sessions", PROJECTS_DIR=root / "projects",
                                STATE_DIR=root / "hooks", RUNS_DIR=root / "runs"):
                views = fleet.collect("/repo", [], NOW, [])
        workers = views[0].workers
        self.assertEqual((workers.orphaned, workers.running, workers.done), (2, 0, 0))
        health, cells = fleet.rows(views, NOW)[0]
        self.assertEqual((health.state, health.alert), ("dead-worker", True))
        self.assertIn("Q-2", cells[-1])
        self.assertIn("state=error", fleet.status_report("trading-ui", health))

    def test_silent_worker_alerts_even_while_orchestrator_is_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "Q-1"
            d.mkdir()
            (d / "turn.json").write_text(json.dumps({"wrapper_pid": os.getpid(), "started_at": NOW - 2 * 3600}))
            (d / "beat.json").write_text(json.dumps({"last_event_at": NOW - 20 * MIN, "inflight_cmd_since": None}))
            workers = fleet.codex_workers([d])
        wait = hooked(triage=fleet.Triage("wait", "waiting for Q-1", NOW))
        v = fleet.View("trading-ui", session(), wait, None, workers)
        self.assertFalse(fleet.classify(v, NOW).alert)
        health = fleet.classify(v, NOW + 1)
        self.assertEqual((health.state, health.alert), ("stalled", True))
        self.assertIn("Q-1 silent", health.detail)

    def test_long_gate_is_never_silent_but_alerts_after_ninety_minutes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "Q-1"
            d.mkdir()
            (d / "turn.json").write_text(json.dumps({"wrapper_pid": os.getpid(), "started_at": NOW - 2 * 3600}))
            (d / "beat.json").write_text(json.dumps({"last_event_at": NOW - 30 * MIN, "inflight_cmd_since": NOW - 90 * MIN}))
            workers = fleet.codex_workers([d])
        v = fleet.View("trading-ui", session(), hooked(), None, workers)
        self.assertFalse(fleet.classify(v, NOW).alert)
        self.assertNotIn("silent", fleet.pace(workers.jobs, NOW))
        health = fleet.classify(v, NOW + 1)
        self.assertEqual((health.state, health.alert), ("stalled", True))
        self.assertIn("command", health.detail)

    def test_codex_workers_count_live_pids_and_finished_turns(self):
        with tempfile.TemporaryDirectory() as tmp:
            live, done = Path(tmp) / "Q-1", Path(tmp) / "Q-2"
            live.mkdir()
            done.mkdir()
            (live / "pid").write_text(str(os.getpid()))
            (done / "exit_code").write_text("0")
            self.assertEqual(fleet.codex_workers([live, done]), fleet.Workers(1, 1))

    def test_malformed_hook_state_is_skipped_and_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "good.json").write_text(json.dumps({"sessionId": "s1", "status": "busy"}))
            (root / "bad.json").write_text("{not json")
            original, fleet.STATE_DIR = fleet.STATE_DIR, root
            try:
                warnings = []
                states = fleet.load_hooked(warnings)
            finally:
                fleet.STATE_DIR = original
        self.assertEqual((list(states), len(warnings)), (["s1"], 1))


if __name__ == "__main__":
    unittest.main()
