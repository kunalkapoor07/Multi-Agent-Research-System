"""Fictional offline fixtures for the public example workspace."""

from citations import append_citation_audit

SAMPLE_TOPIC = "Planning a heat pump pilot for public libraries"

_REPORT = """# Planning a heat pump pilot for public libraries

Heat pump performance depends on building conditions. This fictional example
shows how a research report can turn source material into a testable proposal.

## What to measure

- Record outdoor temperature, electricity use, and indoor comfort during the
  pilot. Record opening hours and occupancy so comparisons have context.
  [Example monitoring plan](https://example.org/monitoring-plan)
- Separate installation, maintenance, and operating costs when comparing
  buildings. Use the same accounting period for each site.
  [Example evaluation notes](https://example.net/evaluation-notes)

## What an earlier trial showed

- In a fictional trial, electricity use fell by 14% in the first heating season.
  [Example evaluation notes](https://example.net/evaluation-notes)
- Indoor comfort scores improved at 9 of 12 sites.
  [Example evaluation notes](https://example.net/evaluation-notes)

## Decision

Agree on success criteria before installing equipment. Review cost and comfort
after a full heating season before expanding the pilot.

## Sources

- [Example monitoring plan](https://example.org/monitoring-plan)
- [Example evaluation notes](https://example.net/evaluation-notes)
"""


def example_results():
    pages = [
        {"url": "https://example.org/monitoring-plan",
         "text": "The fictional monitoring plan tracks outdoor temperature, electricity use, indoor comfort, occupancy, and opening hours."},
        {"url": "https://example.net/evaluation-notes",
         "text": "The fictional evaluation separates installation, maintenance, and operating costs and uses a common accounting period. "
                 "In the first heating season, electricity use fell by 14% across the fictional trial. "
                 "Indoor comfort scores improved at 7 of 12 sites."},
    ]
    return {
        "report": append_citation_audit(_REPORT, pages),
        "plan": ["heat pump pilot monitoring in public libraries", "building retrofit cost comparison"],
        "pages": pages,
        "critic": "The example draft needed a clearer success criterion and a defined measurement period. The revised report adds both.",
    }
