---
title: Layout patterns - landing, pricing, features, dashboards, forms, settings, onboarding, empty states
tags: [design, layout, patterns, responsive, pricing, dashboard, forms]
last_checked: 2026-12-05
sources: [https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/, https://www.nngroup.com/articles/empty-state-interface-design/, https://www.nngroup.com/articles/web-form-design/, https://www.w3.org/WAI/tutorials/forms/, https://www.w3.org/WAI/WCAG22/Understanding/reflow.html]
licence: Our own words; no third-party text quoted.
---
# Layout patterns

Each pattern says what the layout is for, how it works on a narrow screen (375 px, a phone) and
on a wide one (1280 px, a laptop), and where it goes generic. Design the narrow variant first:
it forces a reading order, and the wide variant then adds columns rather than inventing one.
Content must reflow at 320 px without sideways scrolling (WCAG 1.4.10).

## Landing page

A landing page has one job: get a specific visitor to take one action. Lead with the most
concrete thing you can show: the product itself, the food, the result, a real number. The
headline states what the visitor gets; the primary action sits next to it; proof (real reviews,
real logos, a demo) comes right after. Order the rest by the visitor's questions: what is it,
is it for me, does it work, what does it cost, how do I start.

Narrow: one column; headline, a one-line claim, the primary action, then the visual. Keep the
first screen to that; do not stack two buttons of equal weight. Wide: split the first section
asymmetrically (text on 5 of 12 columns, visual on 7, or a full-bleed image with text on it)
instead of centring everything (AP-02). Vary section width and density down the page (AP-17).

## Pricing page

A pricing page answers "which plan is for me and what will I pay" in one scan. Show two to
four plans; name each by who it is for, not by metal colour. Put the price, the billing period
and the one or two differences that decide the choice at the top of each plan; move the long
feature list into a comparison table below. Mark one plan as recommended with a label and a
stronger border or surface, not by making it taller. Put the monthly/yearly toggle above the
plans and show the saving in money, not only in percent. Answer billing questions (cancel,
refunds, taxes, trial) in a short FAQ right under the table.

Pricing page narrow: plans stack vertically with the recommended plan first or clearly labelled;
the comparison table becomes one plan at a time with a plan switcher (tabs or a select), never a
sideways-scrolling table without a sticky first column. Pricing page wide: plans side by side in
equal columns with aligned rows (price, key limits, button) so the eye compares across; the
comparison table has a sticky header row with plan names and buttons.

## Feature sections

Features exist to show why the product is better for this audience. Give them unequal weight:
the one or two features that sell the product get a large block with a real screenshot, demo or
example; minor ones go in a compact list. Each block makes one claim, shows evidence and ends
with what the visitor can do. Avoid the three-identical-cards row (AP-02) and an icon circle on
every item (AP-15).

Narrow: one column, image after the claim, never side-by-side text and image. Wide: alternate
compositions with purpose (a large demo, then a two-column list, then a quote), not a mechanical
left-right zigzag.

## Dashboards

A dashboard answers the questions a person asks every day, in the order they ask them. Start
from those questions (see data-viz.md): put the one or two numbers that drive a decision at top
left, with their trend and comparison; put the exceptions that need action next; put detail
behind a click. Group by question, not by data source. Give every chart a title that states the
answer and a time range. Keep filters in one place (top bar) and show which are active.

Narrow: a single column of the key numbers, then a list of items needing action; charts
simplify (sparklines, fewer series) and tables become cards with the two or three columns that
matter. Wide: a 12-column grid with a fixed sidebar for navigation, key metrics in a row of
three or four tiles, and the main chart wide enough to read. Density follows frequency of use:
operators who live in it want compact rows and keyboard shortcuts; occasional viewers want fewer,
larger, explained numbers.

## Forms

A form is a conversation: ask only what is needed, in the order a person thinks, and say why
anything unusual is asked. One column; labels above fields (always visible, never only a
placeholder); group related fields under a short heading; mark optional fields rather than
required ones when most are required. Size fields to their expected content. Validate on blur
and on submit, not on every keystroke; put the error message next to the field in words that
say how to fix it, and move focus to the first error with a summary at the top for long forms.
The primary button says what happens ("Create account", "Pay 24 EUR"), sits at the end of the
form and is never disabled without saying why.

Narrow: full-width fields, the right input type and `autocomplete` for each (email, tel, postal
code), large touch targets (at least 44 by 44 px), a sticky submit only for long forms. Wide:
still one column of fields, at most about 600 px wide; use the spare width for help text or a
summary panel, not a second column of fields.

## Settings

Settings are visited rarely and searched, not browsed. Group them by the user's goal (profile,
notifications, billing, security, team), put the most used group first, and show the current
value of each setting without opening it. Saving is explicit and confirmed for consequential
changes; toggles that take effect immediately say so. Put destructive actions (delete account,
leave team) in a separate, clearly marked section at the end, with a confirmation that names
the consequence.

Narrow: a list of groups that drills into one group per screen, with a clear back. Wide: a left
navigation of groups and the selected group's settings on the right; a search box at the top
once there are more than about fifteen settings.

## Onboarding

Onboarding gets a new person to their first real success as fast as possible. Ask only what the
first success needs; defer everything else. Prefer doing over telling: a pre-filled example, a
template or an import beats a tour of tooltips. Show progress when there are several steps and
let people skip and come back. The first empty screens are part of onboarding (see empty
states).

Narrow: one step per screen, one question per step, the next action at the bottom within reach
of the thumb. Wide: a centred column of moderate width, with a side panel showing what the
result will look like as the person fills it in.

## Empty states

An empty state is the first thing a new user sees and the screen after "delete all". It says
what will appear here, why it is empty, and gives the one action that fills it (create, import,
connect, clear filters). Distinguish first use (teach and invite), no results (show the query
and how to widen it), cleared (confirm and offer undo) and error (say what failed and how to
retry). An illustration is optional; the action is not.

Narrow: short text and one full-width action, no large illustration pushing the action below the
fold. Wide: the empty state sits where the content will appear, in the same container, so the
layout does not jump when the first item arrives.
