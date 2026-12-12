#!/usr/bin/env python3
"""Nothing in this repository runs on a timer (#1823).

The nightly, the weekly coverage and mutation sweep, and Dependabot's monthly
version updates cost Actions minutes and mostly produced red runs agents then
spent time on. A signal is dispatched by hand. This holds the workflows to
that, so a `schedule:` cannot come back with a copied trigger block, and
Dependabot's config file (the version updates' schedule) cannot either.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"

# Where a YAML comment starts: a `#` at the line's start or after a space.
COMMENT = re.compile(r"(^|\s)#.*$")
# `schedule` as an event of the `on:` block, however it is spelled: a key at
# any indent, quoted or in a flow map (`{ schedule: [...] }`), an item of a
# flow list (`[push, schedule]`), or the one event (`on: schedule`).
EVENT = re.compile(
    r"""(^|[\s{,])["']?schedule["']?\s*:"""
    r"""|[\[,]\s*["']?schedule["']?\s*[\],]"""
    r"""|^["']?on["']?\s*:\s*["']?schedule["']?\s*$""",
    re.MULTILINE,
)


def triggers(workflow: str) -> str:
    """A workflow's `on:` block, comments dropped: its line and what is indented under it."""
    block: list[str] = []
    for line in workflow.splitlines():
        if not block:
            if re.match(r"""["']?on["']?\s*:""", line):
                block.append(line)
        elif line[:1].isspace() or not line:
            block.append(line)
        elif not line.startswith("#"):
            break
    return "\n".join(COMMENT.sub("", line) for line in block)


def scheduled(workflow: str) -> bool:
    """Whether a workflow's text asks GitHub to run it on a schedule."""
    return EVENT.search(triggers(workflow)) is not None


def workflows() -> list[Path]:
    """Every file GitHub reads as a workflow: both spellings of the extension."""
    return sorted(p for p in WORKFLOWS.iterdir() if p.suffix in (".yml", ".yaml"))


class NoScheduledSignals(unittest.TestCase):
    def test_no_workflow_runs_on_a_schedule(self) -> None:
        for path in workflows():
            self.assertFalse(
                scheduled(path.read_text(encoding="utf-8")),
                f"{path.name} runs on a schedule. Nothing here runs on a timer"
                " (#1823): remove its `schedule:` trigger and dispatch it by hand.",
            )

    def test_no_dependabot_version_updates_are_configured(self) -> None:
        found = sorted(p.name for p in (ROOT / ".github").glob("dependabot.y*ml"))
        self.assertEqual(
            found,
            [],
            f"{found} schedules Dependabot's version updates, which are off (#1823)."
            " Security alerts and updates are a repository setting, not a file here.",
        )

    def test_a_schedule_is_seen_however_it_is_spelled(self) -> None:
        for on in (
            'on:\n  schedule:\n    - cron: "30 5 * * 6"\n  workflow_dispatch:\n',
            'on:\n    schedule:\n        - cron: "30 5 * * 6"\n',
            'on:\n  "schedule":\n    - cron: "30 5 * * 6"\n',
            'on:\n  schedule :\n    - cron: "30 5 * * 6"\n',
            'on:\n  { workflow_dispatch: {}, schedule: [{ cron: "30 5 * * 6" }] }\n',
            'on :\n  schedule:\n    - cron: "30 5 * * 6"\n',
            '"on":\n  schedule:\n    - cron: "30 5 * * 6"\n',
            "on: [push, schedule]\n",
            "on: [schedule]\n",
            "on: schedule\n",
        ):
            with self.subTest(on=on):
                self.assertTrue(scheduled(f"name: x\n{on}jobs:\n"))

    def test_a_dispatched_workflow_that_only_talks_about_schedules_passes(self) -> None:
        workflow = (
            "# It ran on a schedule once.\n"
            "name: x\n"
            "on: # no schedule: here\n"
            "  # No `schedule:` beside it.\n"
            "  workflow_dispatch: # schedule: gone\n"
            "    inputs:\n"
            "      crate:\n"
            '        description: "not on a schedule"\n'
            "jobs:\n"
            "  schedule:\n"
            "    runs-on: ubuntu-24.04\n"
        )
        self.assertFalse(scheduled(workflow))
        self.assertFalse(scheduled("name: x\non: [push, workflow_dispatch]\njobs:\n  schedule:\n"))


if __name__ == "__main__":
    unittest.main()
