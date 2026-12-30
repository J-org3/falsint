"""Interactive, offline review of saved evidence."""

import csv
import os
from pathlib import Path
import shlex
import shutil
import sys

from .audit import REVIEW, parse_date
from .banner import banner, paint, terminal_supports_ansi
from .output import finding_lines
from .session import review, save, show_catalog

COMMANDS = ("audit", "back", "banner", "catalog", "clear", "demo", "exit", "export",
            "help", "run", "set", "show", "unset", "use")
OPTIONS = {"set": ("inputs", "date"), "use": ("audit", "demo"), "unset": ("date",),
           "show": ("all", "options"), "catalog": ("all",)}

HELP = """Workspace
  demo                     Load synthetic examples and review them
  audit FILE [FILE ...]    Open local exports immediately
  use audit | use demo     Select a workspace without running it
  set inputs FILE ...      Select one or more files for the audit
  set date YYYY-MM-DD      Shared UTC capture date (unset date to clear)
  show options             Inspect the current workspace
  run                      Run the selected workspace again

Review
  show                     List flagged groups
  show all                 Include every group
  show F0001               Inspect one group and its source references
  export FILE              Save the full audit as a new .csv or .json

Console
  catalog [all]            Inspect the active historical catalog
  banner | clear           Redraw the banner or clear the screen
  back                     Clear the workspace and return to the main prompt
  help | exit              Show these commands or close the console

Put paths with spaces in quotes. No network connections are made."""


def split_command(line):
    # Keep Windows separators literal, including inside quoted paths.
    lexer = shlex.shlex(line, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = ""
    return list(lexer)


class Console:
    def __init__(self, catalog, no_color=False):
        self.catalog = catalog
        self.ansi = terminal_supports_ansi()
        self.color = self.ansi and not (no_color or "NO_COLOR" in os.environ)
        self.line_editor = None
        self.reset()

    def complete(self, text, index):
        prefix = self.line_editor.get_line_buffer()[:self.line_editor.get_begidx()].split()
        choices = COMMANDS if not prefix else ()
        if len(prefix) == 1:
            choices = OPTIONS.get(prefix[0].lower(), ())
        matches = [word + " " for word in choices if word.startswith(text.lower())]
        return matches[index] if index < len(matches) else None

    def reset(self, mode=None):
        self.mode = mode
        self.paths = []
        self.captured = None
        self.report = None

    def prompt(self):
        name = paint("falsint", "red", self.color, prompt=bool(self.line_editor))
        context = f" ({self.mode})" if self.mode else ""
        return name + context + " > "

    def message(self, label, text, tone="cyan"):
        print(paint(f"[{label}]", tone, self.color), text)

    def options(self):
        print(f"  Workspace   {self.mode or 'none'}")
        if self.mode == "demo":
            print("  Inputs      Bundled synthetic exports")
            print("  Capture     2026-11-01")
        else:
            print(f"  Capture     {self.captured or 'unknown'}")
            if not self.paths:
                print("  Inputs      No files selected")
            for number, path in enumerate(self.paths, 1):
                print(f"  S{number:<10}  {str(path)!r}")
        print(f"  Catalog     {sum(self.catalog.counts.values())} entries")
        print(f"  Results     {'loaded' if self.report else 'none'}")

    def run(self):
        if not self.mode:
            raise ValueError("Select 'use audit' or try 'demo'.")
        self.report = None
        self.report = review(self.catalog, self.paths, self.captured, demo=self.mode == "demo")
        if self.mode == "demo":
            self.message("*", "Synthetic example. All URLs use the reserved .example domain.")
        totals = self.report["summary"]
        self.message("+", f"Records {totals['records']}  /  Groups {totals['groups']}  /  "
                          f"Review queue {totals['needs_review']}")
        self.show("")

    def require_report(self):
        if self.report is None:
            raise ValueError("No results loaded. Use 'run' or 'demo' first.")

    def show(self, selector):
        if selector == "options":
            self.options()
            return
        self.require_report()
        findings = self.report["findings"]
        if selector not in ("", "all"):
            item = next((f for f in findings if f["id"] == selector.upper()), None)
            if not item:
                raise ValueError("Unknown group. Try 'show all' or 'show options'.")
            print("\n".join(finding_lines(item)))
            return
        selected = [f for f in findings if selector or f["state"] in REVIEW]
        if not selected:
            self.message("*", "No groups to show. Use 'show all' to include unflagged groups.")
            return
        width = max(10, shutil.get_terminal_size().columns - 30)
        print(paint("  ID      STATE         ROWS  SITE", "muted", self.color))
        for item in selected:
            rows = item["observations"]
            labels = ", ".join(dict.fromkeys(r["site"] for r in rows))
            if len(labels) > width:
                labels = labels[:width - 3] + "..."
            tone = {"conflict": "red", "inconclusive": "gold", "review": "gold"}
            state = paint(f"{item['state'].upper():<12}", tone.get(item["state"], "cyan"), self.color)
            print(f"  {item['id']:<7} {state} {len(rows):>4}  {labels}")
        self.message("*", f"Inspect a group with 'show {selected[0]['id']}'. Use 'export FILE.json' to save.")

    def execute(self, line):
        words = split_command(line)
        if not words:
            return
        command, args = words[0].lower(), words[1:]
        option = args[0].lower() if args else ""
        if command in ("exit", "quit") and not args:
            return True
        if command in ("help", "?") and not args:
            print(HELP)
        elif command == "banner" and not args:
            print(banner(self.catalog, self.color))
        elif command == "clear" and not args:
            print("\033[2J\033[H" if self.ansi else "\n" * shutil.get_terminal_size().lines, end="")
        elif command in ("back", "reset") and not args:
            self.reset()
            self.message("*", "Workspace cleared.")
        elif command == "catalog" and (not args or args == ["all"]):
            show_catalog(self.catalog, bool(args))
        elif command == "use" and len(args) == 1 and option in ("audit", "demo"):
            self.reset(option)
            self.message("*", "Use 'set inputs FILE ...' then 'run'." if option == "audit"
                         else "Type 'run' for the synthetic demo.")
        elif command == "demo" and not args:
            self.reset("demo")
            self.run()
        elif command == "audit" and args:
            self.reset("audit")
            self.paths = [Path(p).expanduser() for p in args]
            self.run()
        elif command in ("set", "unset"):
            if self.mode != "audit":
                raise ValueError("Select 'use audit' first.")
            if option == "inputs" and len(args) > 1 and command == "set":
                self.paths = [Path(p).expanduser() for p in args[1:]]
            elif option == "date" and len(args) == 2 and command == "set":
                self.captured = parse_date(args[1])
            elif option == "date" and len(args) == 1 and command == "unset":
                self.captured = None
            else:
                raise ValueError("Use 'set inputs FILE ...', 'set date YYYY-MM-DD' or 'unset date'.")
            self.report = None
            self.message("+", "Options updated. Type 'run' to review.")
        elif command == "run" and not args:
            self.run()
        elif command == "show" and len(args) <= 1:
            self.show(option)
        elif command == "export" and len(args) == 1:
            self.require_report()
            path = Path(args[0]).expanduser()
            save(self.report, path)
            self.message("+", f"Saved {path.name!r}")
        else:
            raise ValueError("Unknown command or invalid arguments. Type 'help'.")

    def loop(self):
        if not sys.stdin.isatty():
            return self._loop()
        try:
            import readline
        except ImportError:
            return self._loop()
        self.line_editor = readline
        old = readline.get_completer()
        try:
            readline.set_completer(self.complete)
            libedit = "libedit" in (readline.__doc__ or "")
            readline.parse_and_bind("bind ^I rl_complete" if libedit else "tab: complete")
            return self._loop()
        finally:
            readline.set_completer(old)
            self.line_editor = None

    def _loop(self):
        print(banner(self.catalog, self.color))
        while True:
            try:
                # input() handles local line editing and never invokes an OS shell.
                line = input(self.prompt() if sys.stdin.isatty() else "")
                if self.execute(line):
                    break
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print("\nCancelled. Type 'exit' to quit.")
            except FileExistsError:
                self.message("!", "Output already exists. Choose a new path.", "red")
            except (OSError, ValueError, csv.Error, RuntimeError) as exc:
                self.message("!", str(exc), "red")
        return 0
