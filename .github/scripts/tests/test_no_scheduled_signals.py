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


def triggers(workflow: str) -> str:
    """A workflow's `on:` block, comments dropped: its line and what is indented under it."""
    block: list[str] = []
    for line in workflow.splitlines():
        if not block:
            if re.match(r"""["']?on["']?:""", line):
                block.append(line)
        elif line[:1].isspace() or not line:
            block.append(line)
        elif not line.startswith("#"):
            break
    return "\n".join(line for line in block if not line.lstrip().startswith("#"))


def scheduled(workflow: str) -> bool:
    """Whether a workflow's text asks GitHub to run it on a schedule."""
    on = triggers(workflow)
    first, _, rest = on.partition("\n")
    return bool(re.search(r"\bschedule\b", first) or re.search(r"^  schedule:", rest, re.MULTILINE))


class NoScheduledSignals(unittest.TestCase):
    def test_only_the_named_workflows_run_on_a_schedule(self) -> None:
        for path in sorted(WORKFLOWS.glob("*.yml")):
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
            self.assertTrue(
                scheduled((WORKFLOWS / name).read_text(encoding="utf-8")),
                f"{name} no longer runs on a schedule: take it out of SCHEDULED.",
            )

    def test_a_cron_trigger_is_seen(self) -> None:
        self.assertTrue(scheduled('name: x\non:\n  schedule:\n    - cron: "30 5 * * 6"\n  workflow_dispatch:\njobs:\n'))
        self.assertTrue(scheduled("name: x\non: [push, schedule]\njobs:\n"))

    def test_a_dispatched_workflow_that_only_talks_about_schedules_passes(self) -> None:
        workflow = (
            "# It ran on a schedule once.\n"
            "name: x\n"
            "on:\n"
            "  # No `schedule:` beside it.\n"
            "  workflow_dispatch:\n"
            "    inputs:\n"
            "      crate:\n"
            '        description: "not on a schedule"\n'
            "jobs:\n"
            "  schedule:\n"
            "    runs-on: ubuntu-24.04\n"
        )
        self.assertFalse(scheduled(workflow))


if __name__ == "__main__":
    unittest.main()
