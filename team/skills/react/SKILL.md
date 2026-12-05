---
name: react
description: Use when a React implementation changes state, data fetching, routing, forms, hooks, async rendering, or component composition.
---

# React

The default stack is React with TypeScript strict, Redux Toolkit with RTK
Query, React Router's data router, and React Hook Form with Zod. In an
existing project, follow its established choices instead and say so; do
not add a parallel cache or router to fix one view.

## Who owns each piece of state

| State | Owner |
| --- | --- |
| Server data | RTK Query: the cache, loading and error flags, refetch and invalidation |
| Shared client state (session, preferences, a draft used on two screens) | One Redux Toolkit slice in the store |
| Filters, tabs, selection, pagination | The URL: route params and search params through the router |
| A form's fields and errors | React Hook Form, validated by a Zod schema |
| Everything else (open, hover, a local toggle) | `useState` in the component that uses it |

Keep one owner per value and derive the rest. Never copy server data into
a slice or local state to edit it; edit a form's copy and send a mutation.

## Server data: RTK Query from the OpenAPI spec

Generate the API slice from the backend's contract, `api/openapi.yaml`,
with `@rtk-query/codegen-openapi` (a checked-in config naming the spec,
the empty base API and the output file); never hand-write an endpoint the
spec defines. Regenerate when the spec changes, and treat a diff in the
generated file as a contract change to raise with backend. Give queries
and mutations tags so a mutation invalidates exactly what it changes.
Cancel or ignore stale requests through RTK Query's own request identity;
use optimistic updates only with an undo on failure.

## Routing: the data router

Create the router with `createBrowserRouter`. Each route loads its data in
a `loader` (dispatch the RTK Query endpoint's `initiate`, await `unwrap()`,
then `unsubscribe()`, so the cache stays the single owner and the
component reads it with the generated hook), handles a form submission in an
`action`, and has an `errorElement` that renders a useful recovery for a
failed load or a thrown response. Use `lazy` routes to split the bundle by
page. Read loading state from `useNavigation`, not a local flag.

## Forms: React Hook Form with Zod

One Zod schema per form, shared with the request type where the spec
allows; connect it with `zodResolver`. Show field errors next to the
field, linked with `aria-describedby`; move focus to the first invalid
field on submit; keep what the user typed after a failed request. Map a
server validation error onto the matching field with `setError`.

## Errors and effects

- Wrap each route's content in an error boundary (the route's
  `errorElement`, or `react-error-boundary` around a widget that can fail
  on its own), so one failed component does not blank the page.
- Compute values from props and state during render; use an effect only
  to synchronise with something outside React, with cleanup that survives
  Strict Mode's double mount.
- Key list rows by durable identity, never by position; change a key only
  for an intentional identity change.
- Add memoization only for a measured bottleneck or a referential contract
  another hook depends on.

| Symptom | Check |
| --- | --- |
| Form resets unexpectedly | Component position and keys; the form's `defaultValues` changing on every render. |
| A view shows a prior request's data | The query's arguments and cache key; resolve two reads in reverse order in a test. |
| A mutation does not refresh the list | Its `invalidatesTags` against the list query's `providesTags`. |
| Server and client markup diverge | A non-deterministic first render; move browser-only code behind an effect or a client island. |

Verify user-visible behaviour through rendered controls (Testing Library
queries by role and label) and real results, not by asserting on store
internals. See [React: You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect).
