#!/usr/bin/env python3
"""Patch TWRP GUI2 labels for op60f9l1 (YARP).

Idempotent string edits in bootable/recovery:

 1. gui2/shell/splash.cpp: drop the version line above the device line, so the
    splash bottom shows only the device label.
 2. twrp.cpp device_label(): the splash bottom device label becomes
    "muli · MT6989T_e" (ro.product.device "op60f9l1" -> muli, model -> MT6989T_e;
    ro.product.model stays MTK9400e for the MTP device name).
 3. gui2/gui2.cpp: clear the home page heading texts -- title "YARP" -> ""
    and skip the right-hand version label on the home page.

Usage: patch_gui.py <TWRP_SOURCE/bootable/recovery>
"""
import os
import sys

PATCHES = [
    (
        "gui2/shell/splash.cpp",
        '  lv_obj_t* version = create_label(view.root, options.text_font, kStatusText, options.version);\n'
        '  lv_obj_align(version, LV_ALIGN_BOTTOM_MID, 0,\n'
        '               -(bottom + lv_font_get_line_height(options.small_font) + gui2_core::ui_px(6)));\n'
        '  return view;',
        '  // version label above the device line intentionally removed (YARP splash shows only device line)\n'
        '  return view;',
        'version label above the device line intentionally removed',
        "splash: remove version line above device label",
    ),
    (
        "twrp.cpp",
        '\tstd::string device_label() override {\n'
        '\t\tconst std::string device = android::base::GetProperty("ro.product.device", "");\n'
        '\t\tconst std::string model = android::base::GetProperty("ro.product.model", "");\n'
        '\t\tif (device.empty() || model.empty())\n'
        '\t\t\treturn device + model;\n'
        '\t\treturn device + " · " + model;\n'
        '\t}',
        '\tstd::string device_label() override {\n'
        '\t\treturn "muli · MT6989T_e";\n'
        '\t}',
        'return "muli · MT6989T_e";',
        'device_label: muli · MT6989T_e',
    ),
    (
        "gui2/gui2.cpp",
        'create_page_scaffold(page_kind::HOME, true, "YARP", "", 0, transition);',
        'create_page_scaffold(page_kind::HOME, true, "", "", 0, transition);',
        'create_page_scaffold(page_kind::HOME, true, "", "", 0, transition);',
        "home heading title YARP -> empty",
    ),
    (
        "gui2/gui2.cpp",
        '  if (is_home && scaffold.heading != nullptr) {',
        '  if (false && is_home && scaffold.heading != nullptr) {',
        'if (false && is_home && scaffold.heading != nullptr) {',
        "home heading: skip right-hand version label",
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
        cnt = src.count(old)
        if cnt != 1:
            print("ERROR: anchor found %d times in %s (%s)" % (cnt, path, desc), file=sys.stderr)
            rc = 1
            continue
        src = src.replace(old, new, 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print("patched %s (%s)" % (rel, desc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
