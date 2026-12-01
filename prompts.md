# Request log

## Request 1
- Asked: Add `AGENTS.md` with the request-log instruction and add `prompts.md`.
- Changed: Created `AGENTS.md` with the requested instruction and created this request log.
- Worked: Yes; both files were created.

## Request 2
- Asked: Read the spec and create a desktop app using Tkinter.
- Changed: Created `app.py` with an editable coaster track, ride animation, physics readouts and plots, safety checks, scoring, a physics explainer, and JSON save. Added focused physics tests in `tests/test_app.py`.
- Worked: Yes; all three tests passed, Python diagnostics were clear, and the app launched.

## Request 3
- Asked: Make sure the app can start with `python app.py`.
- Changed: Verified the `app.py` startup entry point by launching it from the project directory.
- Worked: Yes; it remained running after startup.

## Request 4
- Asked: Validate the project one more time and make only necessary changes.
- Changed: Revalidated the app and found that an unreachable-crest ride could stall near its turning point during rollback. Added turning-point handling and a regression test for completing the rollback.
- Worked: Yes; all four tests pass, the Tk ride returns to the start, and JSON saving works.

## Request 5
- Asked: Add a README with instructions for installing and running the app.
- Changed: Added `README.md` with Python/Tkinter requirements, setup checks, run commands, app usage, and test instructions.
- Worked: Yes; the README documents the standard-library setup and how to launch the app.
