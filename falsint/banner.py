"""Falsint's ASCII fingerprint and terminal palette."""

import os
import shutil
import sys

from . import __version__


# One half of the fingerprint, reflected around its last column.
_HALF = (
    "            .oOOOO",
    "         .oOOo:.. ",
    "       .OOo. .oOOO",
    "     .OO: .oOO:.  ",
    "    oO: .OO: .oOOO",
    "   oO  XX  .OO:   ",
    "  OO.  XXXX  .oOOO",
    " .OO .O  XXXX  .  ",
    " OO .OO O  XXXX  O",
    " OO OO .OO   XXXXX",
    " OO OO  OO O   XXX",
    " OO OO  OO   XXXXX",
    " OO 'OO O  XXXX  O",
    " OO. OO  XXXX  .OO",
    " 'OO   XXXX  .OO: ",
    "  'O:  XX  .OO: .O",
    "    .OO  .OO: .OO:",
    "     ':oOO: .OO: .",
    "        ' .OO: .OO",
    "           ':oOO: ",
    "              ':oo",
)
FINGERPRINT = [left + left[-2::-1] for left in _HALF]
TITLE = (
    "#####  ###  #      #### ### #   # #####",
    "#     #   # #     #      #  ##  #   #",
    "####  ##### #      ###   #  # # #   #",
    "#     #   # #         #  #  #  ##   #",
    "#     #   # ##### ####  ### #   #   #",
)

PALETTE = {"red": "1;91", "bright": "1;97", "muted": "90", "gold": "93", "cyan": "96"}


def terminal_supports_ansi():
    if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
        return False
    if os.name == "nt":
        # Request VT output for classic Windows consoles. Fall back to plain text.
        try:
            import ctypes
            from ctypes import wintypes

            kernel = ctypes.windll.kernel32
            kernel.GetStdHandle.restype = wintypes.HANDLE
            handle = wintypes.HANDLE(kernel.GetStdHandle(-11))
            mode = wintypes.DWORD()
            return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode))
                        and kernel.SetConsoleMode(handle, mode.value | 4))
        except (AttributeError, OSError):
            return False
    return True


def paint(text, tone, enabled, *, prompt=False):
    if not enabled:
        return text
    start, end = f"\033[{PALETTE[tone]}m", "\033[0m"
    if prompt:
        # Keep color escapes out of readline's cursor-width calculation.
        return f"\001{start}\002{text}\001{end}\002"
    return start + text + end


def banner(catalog, color=False, width=None):
    if width is None:
        width = shutil.get_terminal_size().columns
    count = sum(catalog.counts.values())
    description = [
        (f"FALSINT  v{__version__}", "bright"),
        ("Question Every Finding.", "red"),
        ("", "muted"),
        ("[+] Offline evidence review", "bright"),
        (f"[+] {count} historical advisories", "bright"),
        (f"[+] {len(catalog.counts)} tools  /  CSV  JSON  NDJSON", "bright"),
        ("", "muted"),
        ("Type help or try demo.", "cyan"),
    ]
    if width < 79:
        lines = []
        if width >= 37:
            lines = [fingerprint_line(line, color) for line in FINGERPRINT]
        lines.extend(paint(label, tone, color) for label, tone in description)
        return "\n".join(lines)
    side = [("", "muted")] * 3 + [(line, "bright") for line in TITLE]
    side += [("", "muted")] + description
    lines = []
    for i, line in enumerate(FINGERPRINT):
        art = "  " + fingerprint_line(line, color)
        if i < len(side) and side[i][0]:
            art += "  " + paint(*side[i], color)
        lines.append(art.rstrip())
    return "\n".join(lines)


def fingerprint_line(line, color):
    if not color:
        return line
    return paint(line.replace("X", "\033[1;97mX\033[1;91m"), "red", True)
