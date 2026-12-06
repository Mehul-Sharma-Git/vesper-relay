# ADR-0001: Stack: Python standard library, SQLite and static files

Status: accepted
Date: 2026-11-09
Decided by: the owner (owner decision; a recorded exception to the Go and React default)
Supersedes: none

## Context
One owner on a home network, no hosting, no accounts (D1, D3). The default stack (Go API, React
with TypeScript, Vite) brings a build step and third-party packages that this app does not need.

## Options
| Option | For | Against |
| --- | --- | --- |
| Default stack: Go API, Vite + React + TypeScript | The stack every later project shares; typed contract | A build step and a toolchain on the laptop for a three-screen app |
| Python 3.11 standard library server, SQLite, static HTML, CSS and JavaScript | Nothing to install beyond Python; no build step; one file to start | Not the default stack; no type checking in the browser code |

Recommendation: the Python standard library, SQLite and static files, because the laptop already
has Python 3.11 and the app has three screens and one owner.

## Decision
The owner chose the Python standard library server with SQLite and static files on 9 Nov 2026,
as an exception to the default stack.

## Consequences
No package manager or build step. A later move to the default stack is a rewrite of server.py
and the UI, and starts with a new record that supersedes this one.
