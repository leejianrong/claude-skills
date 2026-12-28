# Local dev ergonomics

Detail behind principle 17 in `SKILL.md`: a project should be observable, and bringing it up
locally should be one command that behaves predictably.

## Contents
- Bare `make` shows help
- The one-command entry point picks a free port
- Ctrl+C exits quietly

## Bare `make` shows help

A Makefile's first-defined target is what `make` with no arguments runs. If an unrelated
target like `preview` or `build` sits first, a no-argument `make` becomes an accidental
blocking action instead of a menu.

Fix: put a `help` target first (or set `.DEFAULT_GOAL := help`) that lists every other target
with a one-line description. The common pattern is to put `## description` after each target
and have `help` grep and print those lines. A bare `make` should always show what is
available and run nothing.

## The one-command entry point picks a free port

A hardcoded default port (`8080`, `3000`, ...) collides often on a personal machine running
several projects side by side. The fix is not remembering to pass a different `PORT=` each
time. With no port named, have the command try the usual default, fall back to a free one if
it is taken (the next one up, or a random high port by binding port 0), and print the full URL
it landed on. A port the user names explicitly is different: if it is busy, fail with a
one-line message instead of silently serving somewhere else.

A pure-stdlib check (for example a `socket.bind` loop) avoids depending on `lsof` or `nc`
being installed. Keep the socket you bound and hand it to the server, so nothing can take the
port in between, and start listening before printing the URL, so a script or test can connect
as soon as it reads the line.

To test it: occupy the default port and run the command.

## Ctrl+C exits quietly

Ctrl+C is the normal way to stop a dev server, so it must not look like a crash: no traceback,
no stack dump, no `make: *** ... Error 130`, and no child processes left running.

- Catch the interrupt at the entry point (Python: `KeyboardInterrupt`; Node: a `SIGINT`
  handler), shut down, and exit 0. Some servers, uvicorn among them, shut down cleanly and
  then raise the signal again, so the traceback appears even though shutdown worked.
- Bound the graceful shutdown (a few seconds), so an open WebSocket or a slow request cannot
  make Ctrl+C seem to hang.
- Children started in their own session or process group never receive the terminal's Ctrl+C.
  Stop them explicitly, or have them exit when their parent does.

Test it the way a person does it: run the `make` target in a real terminal (or a
pseudo-terminal), with a client connected, press Ctrl+C and read everything it prints. Add a
regression test that sends `SIGINT` to the server process and asserts exit code 0 and an empty
stderr.
