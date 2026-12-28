#!/usr/bin/env python3
"""Route TWRP vibrate() through the regulator-vibrator LED on op60f9l1 (YARP).

Problem: the device's stock Oplus AIDL vibrator HAL cannot drive this
regulator-vibrator LED motor, so TWRP's vib->on() calls are no-ops.  Because
nothing called by DataManager::Vibrate(key) reached the motor, only the
touch-only vibrator_touchd daemon produced any haptics, and it always used
tw_button_vibrate: the tw_keyboard_vibrate / tw_action_vibrate sliders had no
effect at all and every touch felt like the button value.

Fix: in twrpminui/haptics.cpp vibrate(timeout_ms), when the LED brightness
node is writable, pulse it directly (asynchronously, with the same +70 ms
spin-up compensation the touch daemon used).  Now the three GUI sliders take
effect independently:

  tw_button_vibrate   -> taps, toggles, slider confirmations (BUTTON channel)
  tw_keyboard_vibrate -> on-screen keyboard keys (KEYBOARD channel)
  tw_action_vibrate   -> completion of operations lasting >10 s (ACTION)

Idempotent edits in bootable/recovery/twrpminui/haptics.cpp.

Usage: patch_haptics.py <TWRP_SOURCE/bootable/recovery/twrpminui/haptics.cpp>
"""
import sys

PATCHES = [
    (
        "#include <atomic>\n",
        "#include <atomic>\n"
        "#include <thread>  // YARP: async LED vibrator pulse\n",
        "#include <thread>  // YARP: async LED vibrator pulse",
        "haptics.cpp: include <thread>",
    ),
    (
        "    if (timeout_ms <= 0) return -1;\n"
        "    if (timeout_ms > 10000) timeout_ms = 1000;\n",
        "    if (timeout_ms <= 0) return -1;\n"
        "    if (timeout_ms > 10000) timeout_ms = 1000;\n"
        "    /* YARP op60f9l1: the stock Oplus AIDL vibrator HAL cannot drive this\n"
        "     * regulator-vibrator LED motor, so vib->on() is a no-op here.  Pulse\n"
        "     * the LED directly instead (async, so the UI thread is not blocked).\n"
        "     * The ERM motor needs ~150 ms of drive to be felt, so keep the same\n"
        "     * +70 ms compensation the old touch daemon used. */\n"
        "    if (access(\"/sys/class/leds/vibrator/brightness\", W_OK) == 0) {\n"
        "        static std::atomic<unsigned> yarp_vib_seq{0};\n"
        "        const unsigned seq = ++yarp_vib_seq;\n"
        "        int pulse_ms = timeout_ms + 70;\n"
        "        if (pulse_ms > 600) pulse_ms = 600;\n"
        "        write_to_file(\"/sys/class/leds/vibrator/brightness\", \"100\");\n"
        "        std::thread([seq, pulse_ms]() {\n"
        "            usleep(pulse_ms * 1000);\n"
        "            if (yarp_vib_seq.load() == seq)\n"
        "                write_to_file(\"/sys/class/leds/vibrator/brightness\", \"0\");\n"
        "        }).detach();\n"
        "        return 0;\n"
        "    }\n",
        "yarp_vib_seq",
        "haptics.cpp: LED-backed vibrate(timeout_ms)",
    ),
]


def main():
    if len(sys.argv) != 2:
        print("usage: patch_haptics.py <haptics.cpp>", file=sys.stderr)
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
