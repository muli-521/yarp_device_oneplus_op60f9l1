#!/usr/bin/env python3
"""Patch TWRP sources for op60f9l1 (YARP).

Idempotent edits:

data.cpp (SetDefaultValues):
  1. default timezone CST6CDT (US Central) -> CST-8 (China Standard Time, UTC+8)
  2. clock 12-hour -> 24-hour (tw_military_time = true)
  3. MTP disabled by default (tw_mtp_enabled = false)

twrp.cpp (boot sequence, next to the try_mtp check):
  4. Never auto-start MTP at boot: a persisted tw_mtp_enabled=1 (written by
     older builds or a previous Mount-page toggle into
     /mnt/vendor/persist/TWRP/.twrp_settings) overrides the default from
     data.cpp, so reset it to 0 before the try_mtp check. MTP then only starts
     when the user enables it manually from the Mount page.

Usage: patch_data.py <TWRP_SOURCE/bootable/recovery/data.cpp>
       patch_data.py <TWRP_SOURCE/bootable/recovery>   (directory form)
The sibling twrp.cpp is patched automatically.
"""
import os
import sys

DATA_PATCHES = [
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

TWRP_PATCHES = [
    (
        '  const bool try_mtp = DataManager::GetIntValue("tw_mtp_enabled")\n'
        '      && mtp_crash_check == "0" && !crash_counter',
        '  // YARP op60f9l1: never auto-start MTP at boot.  A saved\n'
        '  // tw_mtp_enabled=1 in .twrp_settings (older builds or a previous\n'
        '  // Mount-page toggle) overrides the data.cpp default, so reset it to\n'
        '  // 0 here; MTP only starts when enabled manually from the Mount page.\n'
        '  if (DataManager::GetIntValue("tw_mtp_enabled") != 0)\n'
        '    DataManager::SetValue("tw_mtp_enabled", 0);\n'
        '  const bool try_mtp = DataManager::GetIntValue("tw_mtp_enabled")\n'
        '      && mtp_crash_check == "0" && !crash_counter',
        '  // YARP op60f9l1: never auto-start MTP at boot.',
        "MTP: forced off at boot (twrp.cpp)",
    ),
]


def apply_patches(path, patches):
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
    except OSError as exc:
        print("ERROR: cannot read %s: %s" % (path, exc), file=sys.stderr)
        return 1

    rc = 0
    for old, new, marker, desc in patches:
        if marker in src:
            print("%s: already patched, skip" % desc)
            continue
        cnt = src.count(old)
        if cnt != 1:
            print("ERROR: anchor found %d times for %s in %s" % (cnt, desc, path), file=sys.stderr)
            rc = 1
            continue
        src = src.replace(old, new, 1)
        print("patched %s" % desc)

    if rc == 0:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    return rc


def main():
    if len(sys.argv) != 2:
        print("usage: patch_data.py <data.cpp | recovery dir>", file=sys.stderr)
        return 2
    arg = sys.argv[1]
    rec_dir = arg if os.path.isdir(arg) else os.path.dirname(arg)
    rc = apply_patches(os.path.join(rec_dir, "data.cpp"), DATA_PATCHES)
    rc |= apply_patches(os.path.join(rec_dir, "twrp.cpp"), TWRP_PATCHES)
    return rc


if __name__ == "__main__":
    sys.exit(main())
