# Falsint console

Start from the source directory with `python -m falsint`, run `python falsint.pyz` with the portable archive, or type `falsint` after installing the wheel. The banner appears automatically in an interactive terminal. For an explicit entry point use `python -m falsint console`.

![Falsint ASCII fingerprint and a synthetic review queue](console.png)

## First session

Enter these commands at the `falsint >` prompt, one line at a time.

```text
demo
show F0001
show all
export demo-review.json
back
exit
```

The example keeps two observations of the same URL. Their source tools merged corrections on opposite sides of the example capture date. Use the linked references to decide what needs a closer look. Falsint never visits the URLs in your data.

## Use saved files

The following example assumes you are in the source directory.

```text
use audit
set inputs examples/sherlock.csv examples/maigret.json
set date 2026-11-01
show options
run
show F0001
export review.csv
```

For a quick review with unknown dates, type `audit examples/maigret.json`. It starts a fresh audit workspace and runs immediately. Put paths with spaces in double quotes, including Windows paths. Set a date only when all inputs share the same UTC capture date. Use `unset date` to remove it. Changed inputs or dates invalidate the previous results. Run again before exporting.

## Controls

| Command | Action |
| --- | --- |
| `help` or `?` | Show available commands |
| `banner` | Print the fingerprint again |
| `clear` | Clear the screen on supported terminals |
| `catalog` or `catalog all` | Inspect the local catalog or list references |
| `show` or `show all` | List the review queue or all groups |
| `show F0001` | Display evidence and references for a group |
| `export FILE.json` or `export FILE.csv` | Save the full audit to a new file |
| `back` | Clear the selected workspace and results |
| `exit` or `quit` | End the session |

Ctrl+C cancels the current input and returns to the prompt. Python builds with readline support also offer Tab completion and arrow-key navigation. Falsint does not write a command history file. Commands and paths may remain in your terminal scrollback.

For plain output run `python -m falsint console --no-color` or set the `NO_COLOR` environment variable. Use a terminal at least 80 columns wide for the full side-by-side banner. Exact colors depend on your terminal palette. For a different local catalog, start with `python -m falsint console --catalog my-catalog.csv`.

For scripts, keep using one-shot commands such as `python -m falsint demo --json`. Batch output is independent of the console.
