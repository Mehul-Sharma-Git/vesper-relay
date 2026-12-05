---
title: Data visualisation - chart by question, dashboard density, Bklit charts
tags: [design, data visualisation, charts, dashboard, bklit]
last_checked: 2026-12-05
sources: [https://github.com/bklit/bklit-ui, https://github.com/bklit/bklit-ui/blob/main/llms.txt, https://ui.shadcn.com/charts, https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html, https://datavizproject.com/]
licence: Our own words; no third-party text quoted. Bklit chart components are MIT; Bklit Studio is proprietary and excluded.
---
# Data visualisation

A chart answers a question. Name the question first, then pick the chart that answers it with
the least effort for the reader, then write a title that states the answer.

## Chart by question

| Question | Chart | Avoid |
| --- | --- | --- |
| How did one value change over time? | Line (area when the total volume matters) | Bars for long daily series |
| How do a few categories compare? | Bar, sorted by value; horizontal when labels are long | Pie with more than four slices |
| How does a whole split into parts? | Stacked bar, or a ring/pie with at most four parts | 3D anything |
| Where do people drop out of a process? | Funnel | A line chart of stage counts |
| How are two measures related? | Scatter | Two y-axes on one line chart |
| How is one value distributed? | Histogram (bar with binned values) | Averages alone |
| How do several measures compare for a few items? | Radar only for a few items on the same scale; otherwise a table | Radar with many series |
| Where do flows go between stages? | Sankey | Nested pies |
| How does a value vary by region? | Choropleth map, normalised per person or per area | Raw totals on a map |
| How did a price move within each period? | Candlestick | A line that hides the range |
| Is one value on target right now? | Gauge or a single number with a target | A gauge for a value without a target |
| What is happening right now? | Live line with a short window | Animated full re-renders |
| How does activity vary by day and hour? | Heatmap | Many small line charts |
| How do nested categories split? | Sunburst, or a treemap | Deep pies |

When a table answers the question faster (exact values, many columns, look-up), use a table.

## Rules for every chart

- The title states the answer ("Orders doubled since March"), the subtitle the measure and range.
- Start bar axes at zero; line axes may start elsewhere if labelled.
- Label lines directly at their end instead of a legend when there are up to four series.
- Use the data palette from the tokens, not the brand accent; one highlight colour for the series
  that matters and neutrals for context. Series colours keep 3:1 contrast against the background
  (WCAG 1.4.11) and never rely on colour alone: add labels, markers or patterns.
- Show units, time zone and data freshness. Format numbers for reading (12.4k, 3.2 %).
- Every chart has a text alternative: a short summary and the data as a table behind a toggle.
- Tooltips work on focus and touch, not only hover.
- Animate a chart once on first view and on data change with a short transition; respect reduced
  motion; never animate continuously except a live chart.

## Dashboard density

Density follows how often and how expertly the page is used. Daily operators want compact rows,
small multiples, sparklines next to numbers and keyboard navigation: more on one screen beats
clicks. Occasional or executive viewers want three to five big numbers with trend and comparison,
one or two explained charts, and detail on demand. Either way: one key number per tile with its
change and the comparison period; group tiles by question; put exceptions that need action above
general trends; keep at most about six charts on the first screen. Layout guidance is in
layout-patterns.md (Dashboards).

## Bklit charts and when each fits

Bklit UI is an MIT library of React chart components installed through the shadcn CLI
(`npx shadcn@latest add @bklit/line-chart`, slugs as below), built on d3 and Motion with Tailwind
4 styling; it is re-themed from the designer's tokens like any shadcn component. At the last check
it listed 19 charts (the plan named the 14 it had in November 2026). The slugs follow the docs
pages; confirm each in the registry index (`https://ui.bklit.com/r/registry.json`) or through the
shadcn MCP before installing:

- Area (`area-chart`): volume over time; stacked for parts of a total over time.
- Bar (`bar-chart`): comparing categories or periods; grouped or stacked.
- Candlestick (`candlestick-chart`): open, high, low, close per period for prices.
- Choropleth (`choropleth-chart`): a rate by region on a map; normalise the values.
- Composed (`composed-chart`): bars and a line on one time axis, such as volume and a rate; use
  sparingly and label both scales.
- Funnel (`funnel-chart`): drop-off between ordered stages of a process.
- Gauge (`gauge-chart`): one value against a target or a range.
- Heatmap (`heatmap-chart`): intensity over two dimensions, such as day by hour.
- Line (`line-chart`): change over time for one to four series.
- Live line (`live-line-chart`): a streaming value with a short moving window.
- Pie (`pie-chart`): a part of a whole with at most four parts.
- Profit/loss line (`profit-loss-line`): a value above and below a baseline, coloured by sign
  (with a sign or label too).
- Radar (`radar-chart`): a few items across several measures on the same scale.
- Radial (`radial-chart`): progress of a few values toward their targets.
- Ring (`ring-chart`): a pie with a hole for a central total; same limits as pie.
- Sankey (`sankey-chart`): flows between stages or categories.
- Scatter (`scatter-chart`): the relation between two measures, outliers and clusters.
- Sparkline (`sparkline`): a trend inline next to a number, no axes.
- Sunburst (`sunburst-chart`): a hierarchy of parts; only when the hierarchy matters.

Bklit Studio (its hosted editor and `packages/studio`) is proprietary: never copy from it.
