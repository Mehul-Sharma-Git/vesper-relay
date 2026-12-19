# APP_E2E broken variant

Promise it breaks: The end-to-end journeys pass against the built app (R9).

Change: change.patch renames the home page heading from Welcome to Hello, which the seed's journey looks for. Against the final build, J_UI's journeys replace the seed's; prove-checks runs against the seed (qa-handoff.md item 4).

Evidence: [inferred] e2e 'a visitor signs up from the home page' fails; not run here.
