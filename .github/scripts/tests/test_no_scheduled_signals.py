#!/usr/bin/env python3
"""No workflow runs on a schedule, but the ones `SCHEDULED` names with a reason.

The signals (coverage, the mutation sweep) are dispatched by hand: a report
nobody asked for is a report nobody reads, and a sweep whose tracking issue is
closed goes red every week it fires (#341). This holds the workflows to that,
so a `schedule:` cannot come back with a copied trigger block.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"

# The exceptions, each with why it runs unasked.
SCHEDULED = {
    "ci.yml": "the nightly: a gate on `main`, and what saves `main`'s caches (#1758)",
}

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
    def test_only_the_named_workflows_run_on_a_schedule(self) -> None:
        for path in workflows():
            if path.name in SCHEDULED:
                continue
            self.assertFalse(
                scheduled(path.read_text(encoding="utf-8")),
                f"{path.name} runs on a schedule. Signals are dispatched by hand"
                " (docs/mutation-testing.md, *The sweep*): remove its `schedule:`"
                " trigger, or name it in SCHEDULED here with the reason it runs unasked.",
            )

    def test_every_exception_still_has_its_schedule(self) -> None:
        for name in SCHEDULED:
            path = WORKFLOWS / name
            self.assertTrue(
                path.exists() and scheduled(path.read_text(encoding="utf-8")),
                f"{name} no longer runs on a schedule: take it out of SCHEDULED.",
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
