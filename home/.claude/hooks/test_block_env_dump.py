"""Run with `python3 -m unittest discover -s home/.claude/hooks`."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("block-env-dump.py")

DUMPS = [
    "env | sort",
    "env 2>&1 | head",
    "X=1 env",
    "sudo env",
    "timeout 5 env",
    "printenv HOME",
    "export -p",
    "bash -c 'env'",
    "bash <<E\nenv\nE",
    'echo "$(env)"',
    "cat <<E\n$(env)\nE",
    "P=env; $P | sort",
    "$P",
    "f() { env; }; f",
    "cat /proc/self/environ",
    "tr '\\0' '\\n' < /proc/1/environ",
]
HARMLESS = [
    "env FOO=1 ls",
    "grep 'env|set' notes.md",
    "python3 - <<E\nset(x)\nenv\nE",
    "jq '.[] | $x' f.json",
    "cat > notes <<'E'\nenv\nE",
    "echo 'never read /proc/1/environ'",
    'G="git -C x"; $G log',
    "$S/run.sh",
    "set -e",
    "# env\nls",
]


def denied(command):
    event = json.dumps({"tool_input": {"command": command}})
    out = subprocess.run([sys.executable, "-B", HOOK], input=event, capture_output=True, text=True, check=True, timeout=20)
    return '"deny"' in out.stdout


class BlockEnvDump(unittest.TestCase):
    def test_refuses_commands_that_print_the_environment(self):
        self.assertEqual([c for c in DUMPS if not denied(c)], [])

    def test_allows_commands_that_only_mention_it(self):
        self.assertEqual([c for c in HARMLESS if denied(c)], [])


if __name__ == "__main__":
    unittest.main()
