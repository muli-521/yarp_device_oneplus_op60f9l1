#!/usr/bin/env python3
"""Patch TWRP data.cpp defaults for op60f9l1 (YARP).

Idempotent edits in bootable/recovery/data.cpp SetDefaultValues():

  1. default timezone CST6CDT (US Central) -> CST-8 (China Standard Time, UTC+8)
  2. clock 12-hour -> 24-hour (tw_military_time = true)
  3. MTP disabled by default at boot (tw_mtp_enabled = false)

TWRP stores these as persistent defaults (written to /data/media/0/TWRP/.twrps on
first boot); there is no BoardConfig flag for them, so they are patched here the
same way patch_twrp.py / patch_gui.py patch their files.

Usage: patch_data.py <TWRP_SOURCE/bootable/recovery/data.cpp>
"""
import sys

PATCHES = [
    (
        'persist_[TW_TIME_ZONE_VAR] = "CST6CDT,M3.2.0,M11.1.0";',
        'persist_[TW_TIME_ZONE_VAR] = "CST-8";',
        'persist_[TW_TIME_ZONE_VAR] = "CST-8";',
        "timezone: CST-8 (UTC+8)",
    ),
    (
        'persist_[TW_TIME_ZONE_GUISEL] = "CST6;CDT,M3.2.0,M11.1.0";',
        'persist_[TW_TIME_ZONE_GUISEL] = "CST-8";',
        'persist_[TW_TIME_ZONE_GUISEL] = "CST-8";',
        "timezone guisel: CST-8",
    ),
    (
        'persist_["tw_military_time"] = false;',
        'persist_["tw_military_time"] = true;',
        'persist_["tw_military_time"] = true;',
        "clock: 24-hour",
    ),
    (
        '  persist_["tw_mtp_enabled"] = true;',
        '  persist_["tw_mtp_enabled"] = false;',
        '  persist_["tw_mtp_enabled"] = false;',
        "MTP: off by default",
    ),
]


def main():
    if len(sys.argv) != 2:
        print("usage: patch_data.py <data.cpp>", file=sys.stderr)
        return 2
    path = sys.argv[1]
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
    except OSError as exc:
        print("ERROR: cannot read %s: %s" % (path, exc), file=sys.stderr)
        return 1

    rc = 0
    for old, new, marker, desc in PATCHES:
        if marker in src:
            print("%s: already patched, skip" % desc)
            continue
        cnt = src.count(old)
        if cnt != 1:
            print("ERROR: anchor found %d times for %s" % (cnt, desc), file=sys.stderr)
            rc = 1
            continue
        src = src.replace(old, new, 1)
        print("patched %s" % desc)

    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    return rc


if __name__ == "__main__":
    sys.exit(main())
