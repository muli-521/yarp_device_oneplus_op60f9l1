#!/usr/bin/env python3
"""Patch TWRP GUI2 labels for op60f9l1.

Two small, idempotent string edits in bootable/recovery:

 1. gui2/gui2.cpp show_home_page(): the home page heading shows the title on
    the left ("YARP") and gui2_shell::version_text() on the right ("4.0.0").
    Change the left title to "muli".
 2. gui2/shell/page_scaffold.cpp: kVersionText ("4.0.0") -> "MT6989T_e", which
    is the right-hand text in that heading (also shown on the splash screen).

Usage: patch_gui.py <TWRP_SOURCE/bootable/recovery>
"""
import os
import sys

PATCHES = [
    (
        "gui2/gui2.cpp",
        'create_page_scaffold(page_kind::HOME, true, "YARP", "", 0, transition);',
        'create_page_scaffold(page_kind::HOME, true, "muli", "", 0, transition);',
        'create_page_scaffold(page_kind::HOME, true, "muli"',
        "home heading left title YARP -> muli",
    ),
    (
        "gui2/shell/page_scaffold.cpp",
        'constexpr const char* kVersionText = "4.0.0";',
        'constexpr const char* kVersionText = "MT6989T_e";',
        'kVersionText = "MT6989T_e"',
        "version_text 4.0.0 -> MT6989T_e",
    ),
]


def main():
    if len(sys.argv) != 2:
        print("usage: patch_gui.py <bootable/recovery dir>", file=sys.stderr)
        return 2
    root = sys.argv[1]
    rc = 0
    for rel, old, new, marker, desc in PATCHES:
        path = os.path.join(root, rel)
        try:
            with open(path, "r", encoding="utf-8") as f:
                src = f.read()
        except OSError as exc:
            print("ERROR: cannot read %s: %s" % (path, exc), file=sys.stderr)
            rc = 1
            continue
        if marker in src:
            print("%s: already patched, skip" % rel)
            continue
        if old not in src:
            print("ERROR: anchor not found in %s (%s)" % (path, desc), file=sys.stderr)
            rc = 1
            continue
        src = src.replace(old, new, 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print("patched %s (%s)" % (rel, desc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
