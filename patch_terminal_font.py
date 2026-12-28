#!/usr/bin/env python3
"""Patch YARP/TWRP gui2 terminal font so CJK file names render.

The terminal uses /res/fonts/DroidSansMono.ttf, which has no CJK glyphs, while
the UI font /res/fonts/wqy-microhei.ttf does.  Any non-ASCII character in the
terminal (e.g. a file named "玩机助手2.6.apk") therefore got a zero-width
missing glyph and vanished, leaving only "2.6.apk".

Fix: give the terminal font a fallback TinyTTF font created from the same
wqy-microhei data at the terminal's own size, so ASCII stays monospaced in
DroidSansMono while CJK falls back to wqy-microhei.  LVGL resolves fallbacks
in lv_font_get_glyph_dsc_internal().

Idempotent edits in bootable/recovery/gui2/theme/font_manager.{h,cpp}.

Usage: patch_terminal_font.py <TWRP_SOURCE/bootable/recovery>
"""
import os
import sys

PATCHES_H = [
    (
        "  lv_font_t* terminal_ = nullptr;\n",
        "  lv_font_t* terminal_ = nullptr;\n"
        "  // CJK fallback for the terminal (DroidSansMono has no CJK glyphs);\n"
        "  // created from the UI font data at the terminal's size.\n"
        "  lv_font_t* terminal_fallback_ = nullptr;\n",
        "terminal_fallback_",
        "font_manager.h: terminal_fallback_ member",
    ),
]

PATCHES_CPP = [
    (
        "  terminal_ = lv_tiny_ttf_create_data(terminal_data_, terminal_data_size_,\n"
        "                                    scaled_size(scale, terminal_size_));\n",
        "  terminal_ = lv_tiny_ttf_create_data(terminal_data_, terminal_data_size_,\n"
        "                                    scaled_size(scale, terminal_size_));\n"
        "  terminal_fallback_ = lv_tiny_ttf_create_data(ui_data_, ui_data_size_,\n"
        "                                    scaled_size(scale, terminal_size_));\n"
        "  if (terminal_ != nullptr && terminal_fallback_ != nullptr)\n"
        "    terminal_->fallback = terminal_fallback_;\n",
        "terminal_fallback_ = lv_tiny_ttf_create_data(",
        "font_manager.cpp: create terminal CJK fallback font",
    ),
    (
        "    lv_tiny_ttf_set_size(terminal_, scaled_size(scale_, size));\n"
        "    terminal_size_ = size;\n",
        "    lv_tiny_ttf_set_size(terminal_, scaled_size(scale_, size));\n"
        "    if (terminal_fallback_ != nullptr)\n"
        "      lv_tiny_ttf_set_size(terminal_fallback_, scaled_size(scale_, size));\n"
        "    terminal_size_ = size;\n",
        "lv_tiny_ttf_set_size(terminal_fallback_",
        "font_manager.cpp: keep fallback size in sync on resize_terminal",
    ),
    (
        "  if (terminal_ != nullptr) lv_tiny_ttf_destroy(terminal_);\n"
        "  terminal_ = nullptr;\n",
        "  if (terminal_ != nullptr) lv_tiny_ttf_destroy(terminal_);\n"
        "  if (terminal_fallback_ != nullptr) lv_tiny_ttf_destroy(terminal_fallback_);\n"
        "  terminal_ = nullptr;\n"
        "  terminal_fallback_ = nullptr;\n",
        "lv_tiny_ttf_destroy(terminal_fallback_)",
        "font_manager.cpp: destroy fallback in shutdown",
    ),
]


def apply(path, patches):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    rc = 0
    for old, new, marker, desc in patches:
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


def main():
    if len(sys.argv) != 2:
        print("usage: patch_terminal_font.py <bootable/recovery>", file=sys.stderr)
        return 2
    root = sys.argv[1]
    h = os.path.join(root, "gui2/theme/font_manager.h")
    cpp = os.path.join(root, "gui2/theme/font_manager.cpp")
    for p in (h, cpp):
        if not os.path.isfile(p):
            print("ERROR: missing %s" % p, file=sys.stderr)
            return 1
    rc = apply(h, PATCHES_H)
    rc |= apply(cpp, PATCHES_CPP)
    return rc


if __name__ == "__main__":
    sys.exit(main())
