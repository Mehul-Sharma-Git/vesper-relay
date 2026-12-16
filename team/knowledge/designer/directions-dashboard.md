---
title: Direction playbook - dashboard and internal tool
tags: [design, direction, dashboard, internal tool, operations, admin]
last_checked: 2026-12-05
sources: [https://www.nngroup.com/articles/dashboards-preattentive/, https://www.w3.org/WAI/ARIA/apg/patterns/grid/]
licence: Our own words; no third-party text quoted.
---
# Dashboard and internal tool (admin, operations, analytics)

## Audience

People who use it as part of their job, often for hours a day: operators, support staff,
managers, analysts. They know the domain well, value speed and accuracy over delight, and
remember where things are. A smaller group visits occasionally to check a few numbers.

## Typical jobs

See what needs attention now; find a record by name, ID or filter; review and act on a list
(approve, assign, refund, edit) one item or many at a time; follow a metric over time and compare
periods; export data; configure rules and permissions.

## Directions that work

- Ledger: compact rows, tabular figures, a persistent totals or discrepancy bar, keyboard-first
  actions, inline editing; a light neutral theme with colour reserved for status.
- Command centre: a dark-first theme for monitoring, with live values, sparklines and an
  exceptions list that sorts itself; motion only for changes that need attention.
- Workspace: a list on the left and the selected item's detail on the right, with a command
  palette, so a person never loses their place; suits support and review queues.
- Briefing: for occasional viewers, a short page of three to five big numbers with explained
  trends and a narrative summary, linking into the detailed views.

## Traps

Decorative charts that answer nothing (data-viz.md: chart by question); a grid of identical
metric cards with no hierarchy; tables that become cards at laptop widths; hiding bulk actions;
filters that reset on navigation; colour as the only status signal; spinners instead of skeletons
for slow queries; marketing styling (gradients, big rounded cards, hover lifts) in a tool used all
day (AP-01, AP-08, AP-18).
