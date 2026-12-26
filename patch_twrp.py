#!/usr/bin/env python3
"""Patch TWRP partitionmanager.cpp for op60f9l1.

Two independent hunks (each idempotent, matched by its own marker):

 1. UnmapSuperDevices(): the device's mount_vendor.sh mounts the real
    vendor/odm/vendor_dlkm/odm_dlkm partitions under /mnt/... (vendor even gets
    an overlayfs on top) so the ramdisk's bundled /vendor KeyMint blobs are not
    shadowed.  TWRP's UnmapSuperDevices() only unmounts each super partition's
    fstab Mount_Point once, so those /mnt mounts keep the device-mapper devices
    busy and DeleteDevice() fails with EBUSY -> "Unable to unmap dynamic
    partitions." when formatting /data.  This patch detaches those /mnt mounts
    (repeatedly, to also drop the overlay layer) right before the
    snapshot/super metadata teardown.

 2. SetupFstabPartitions(): wait for sys.op60f9l1.tee_ready=1 right before
    DecryptData().  trustonic_start.sh (started by mount_vendor.sh once
    twrp.storage.ready=1) reads the installed system/vendor patch levels,
    resetprops the dynamic KeyMint VersionInfo props (ro.build.version.release
    / ro.build.version.security_patch / ro.vendor.build.security_patch), then
    starts vendor.keymint-trustonic + keystore2 and only then sets the flag.
    HAL_Configure reads those props once when the KeyMint HAL process starts,
    and every OTA bumps the patch date (16.0.9 -> 2026-07-01, 16.1 ->
    2026-08-01, ColorOS 17 -> 2026-09-01); decrypting before the flag would use
    stale build-time values and fail with "Unable to decrypt metadata
    encryption".
"""
import sys

# ---- hunk 1: unmap the /mnt mounts left by mount_vendor.sh ----------------
ANCHOR1 = "  // Let libsnapshot tear down any OTA-managed mappings for the booted slot."
MARKER1 = "op60f9l1: mount_vendor.sh mounts"

PATCH1 = """  // op60f9l1: mount_vendor.sh mounts the real vendor/odm/vendor_dlkm/odm_dlkm
  // partitions under /mnt/... (vendor gets an overlayfs on top) so the ramdisk's
  // bundled /vendor KeyMint blobs are not shadowed.  The per-partition Unmount
  // loop above only removes the fstab Mount_Point once, so these /mnt mounts
  // keep the device-mapper devices busy and DeleteDevice below fails with EBUSY
  // ("Unable to unmap dynamic partitions.").  Detach them here (repeatedly, to
  // also drop the overlay layer).
  for (const char* mnt : {"/mnt/vendor", "/mnt/odm", "/mnt/vendor_dlkm", "/mnt/odm_dlkm"}) {
    for (int i = 0; i < 8; ++i) {
      if (umount2(mnt, MNT_DETACH) != 0) break;
    }
  }

"""

# ---- hunk 2: wait for trustonic_start.sh before DecryptData() --------------
ANCHOR2 = "  DecryptData();\n"
MARKER2 = "op60f9l1: wait for trustonic_start.sh"

PATCH2 = """  // op60f9l1: wait for trustonic_start.sh (started by mount_vendor.sh on
  // twrp.storage.ready=1).  It reads the installed system/vendor patch levels,
  // resetprops the dynamic KeyMint VersionInfo props (ro.build.version.release /
  // ro.build.version.security_patch / ro.vendor.build.security_patch) and only
  // then starts vendor.keymint-trustonic + keystore2.  HAL_Configure reads those
  // props once at HAL process start, so waiting for its ready flag keeps
  // DecryptData() deterministic across OTAs that bump the patch date
  // (16.0.9 -> 2026-07-01, 16.1 -> 2026-08-01, ColorOS 17 -> 2026-09-01).
  {
    int waited = 0;
    while (waited < 240 && android::base::GetProperty("sys.op60f9l1.tee_ready", "") != "1") {
      usleep(250 * 1000);
      ++waited;
    }
    LOGINFO("op60f9l1: wait tee_ready=%s waited=%dms keymint=%s keystore2=%s\\n",
            android::base::GetProperty("sys.op60f9l1.tee_ready", "").c_str(), waited * 250,
            android::base::GetProperty("init.svc.vendor.keymint-trustonic", "").c_str(),
            android::base::GetProperty("init.svc.keystore2", "").c_str());
  }
  DecryptData();
"""


def main():
    if len(sys.argv) != 2:
        print("usage: patch_twrp.py <partitionmanager.cpp>", file=sys.stderr)
        return 2
    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    changed = False

    if MARKER1 in src:
        print("hunk 1 (unmap /mnt) already patched, skip")
    else:
        if ANCHOR1 not in src:
            print("ERROR: hunk 1 anchor not found in " + path, file=sys.stderr)
            return 1
        src = src.replace(ANCHOR1, PATCH1 + ANCHOR1, 1)
        changed = True
        print("patched hunk 1/2 (unmap /mnt mounts)")

    if MARKER2 in src:
        print("hunk 2 (tee_ready wait) already patched, skip")
    else:
        if src.count(ANCHOR2) != 1:
            print("ERROR: hunk 2 anchor not unique (%d matches) in %s"
                  % (src.count(ANCHOR2), path), file=sys.stderr)
            return 1
        src = src.replace(ANCHOR2, PATCH2, 1)
        changed = True
        print("patched hunk 2/2 (wait for tee_ready before DecryptData)")

    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    return 0


if __name__ == "__main__":
    sys.exit(main())
