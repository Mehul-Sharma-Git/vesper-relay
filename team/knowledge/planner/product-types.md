---
title: Product types - short playbooks by kind of project
tags: [product type, landing page, local business, content site, crud, dashboard, internal tool, saas, api, git change, questions, traps]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs, https://www.gov.uk/service-manual/helping-people-to-use-your-service/understanding-wcag, https://jpattonassociates.com/the-new-backlog/]
licence: Our own words. The focus on what people are trying to get done is adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0).
---
# Product types

Find the nearest kind, start the interview from its questions, and check its traps before the
critique. A real project is often two of these; plan the first journey's kind first.

How to read an entry: **capabilities** are the sections of the tech lead's `capabilities.md` that
usually apply. Ask only about the ones this project needs, on the recommended set. The framework for
each kind is in the owner-decisions skill's needs table; the designer's `directions-*` files cover
how such projects look.

## Landing page or local business site

- **Journey:** someone with one question arrives from a search or a shared link, on a phone, and leaves
  to call, visit, book or sign up.
- **Capabilities:** styling, components, tests, tooling; perhaps animation, maps, email (a contact form).
- **Landing page questions that usually matter:** What is the one thing a visitor should do? What do
  callers ask you most? Which words, prices, hours and photos are real today, and who changes them?
  What makes a stranger trust you? Is the business commercial (it decides which free hosts are allowed)?
- **Traps:** a slogan where the answer should be; invented testimonials, prices or opening hours; a
  contact form with nobody reading the inbox; "open now" worked out in the visitor's time zone;
  analytics added without asking.

## Content site, blog or documentation

- **Journey:** a reader arrives in the middle, from a search, and needs one answer, then perhaps the
  next page.
- **Capabilities:** styling, components, tooling; perhaps internationalisation, dates.
- **Questions:** Who writes, how often, and in what tool are they happy to write? How much exists
  already, and in what format? Do old addresses have to keep working? Who is allowed to publish?
- **Traps:** a CMS for one author who likes text files; no plan for moving the old content; search
  built before there are fifty pages; drafts published by accident; no feed when readers expect one.

## CRUD web app

- **Journey:** a person records something, finds it again later, corrects it, and trusts that it is
  still there.
- **Capabilities:** state and server data, routing, forms and validation, components, tables, dates, data
  access, migrations, tests.
- **Questions:** What is one record, in the owner's words? How many now, and in a year? Who may see and
  change whose? What happens on delete: gone, hidden or recoverable? Is there data to import? Can two
  people edit the same one?
- **Traps:** screens named after tables rather than the task; no empty first screen; delete with no way
  back and no warning; two people overwriting each other in silence; search added because apps have it.

## Dashboard

- **Journey:** someone with a decision to make looks, compares with last time, and acts or relaxes.
- **Capabilities:** charts, tables, dates, state and server data; perhaps realtime.
- **Questions:** What decision does each number change? Compared with what? Where does the data come
  from, how fresh must it be, and who owns it? What should happen when a source is late or wrong?
- **Traps:** every number the source has; charts with no comparison; no "last updated" time; totals that
  disagree with the report people already trust; realtime for figures read once a week.

## Internal tool

- **Journey:** a colleague does the same task many times a day and wants fewer steps.
- **Capabilities:** forms and validation, tables, file uploads, data access; perhaps email.
- **Questions:** May I walk through the last three real cases? Which steps are rules and which are
  habits? What do people keep in a side spreadsheet, and why? Who decides on exceptions? What must be
  on record afterwards?
- **Traps:** a happy path nobody follows on a Monday; mouse-only screens for keyboard people; removing
  the exception that the team relies on; no history of who changed what; assuming "internal" means
  no access rules.

## SaaS with sign-in

- **Journey:** a stranger understands the offer, signs up, reaches the first useful result, comes back,
  and one day pays, or leaves with their data.
- **Capabilities:** nearly all of the app's, plus payments, email and perhaps realtime; hosting, auth
  and deployment as owner decisions.
- **Questions:** Who pays, and who uses it? What is the first useful result, and how soon can a new
  person reach it? One person per account, or teams with roles? What happens to data when an account
  closes? What may support staff see? Which countries?
- **Traps:** building billing before anyone finishes the first journey; one customer seeing another's
  data (make it a named requirement with its own gate); password reset and account closing forgotten;
  a free tier that forbids commercial use; the marketing site and the app planned as one page.

## API or service

- **Journey:** a developer reads one page, makes one call that works, handles one that fails, and puts it
  in their program.
- **Capabilities:** API style, data access, migrations, tests; perhaps realtime.
- **Questions:** Who calls it, how often, and from where? What do they do when it is down? What must
  never change once they depend on it? How do they prove who they are? Is a repeated call safe?
- **Traps:** planning endpoints before the caller's task; errors that say only "bad request"; no limit on
  list sizes; a breaking change with no version; no example that can be copied and run.

## Git change to an existing product

- **Journey:** today's users keep working exactly as before, except for the one thing that changes.
- **Capabilities:** the repository's own. The stack is `"existing repo"` unless the owner asks to change
  it.
- **Questions:** What do you see now, what did you expect, and what is the smallest case that shows it?
  When did it last work? What must not change? Is there data already saved in the old shape? How is it
  released and undone?
- **Traps:** fixing the symptom without a reproduction; tidying nearby code; changing the repository's CI
  uninvited; a new library for one function; forgetting saved data and old clients.
