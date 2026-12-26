#!/usr/bin/env python3
"""Patch TWRP partitionmanager.cpp for op60f9l1.

The device's mount_vendor.sh mounts the real vendor/odm/vendor_dlkm/odm_dlkm
partitions under /mnt/... (vendor even gets an overlayfs on top) so the
ramdisk's bundled /vendor KeyMint blobs are not shadowed.  TWRP's
UnmapSuperDevices() only unmounts each super partition's fstab Mount_Point once,
so those /mnt mounts keep the device-mapper devices busy and DeleteDevice()
fails with EBUSY -> "Unable to unmap dynamic partitions." when formatting /data.

This patch detaches those /mnt mounts (repeatedly, to also drop the overlay
layer) right before the snapshot/super metadata teardown.
"""
import sys

ANCHOR = "  // Let libsnapshot tear down any OTA-managed mappings for the booted slot."

PATCH = """  // op60f9l1: mount_vendor.sh mounts the real vendor/odm/vendor_dlkm/odm_dlkm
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


def main():
    if len(sys.argv) != 2:
        print("usage: patch_twrp.py <partitionmanager.cpp>", file=sys.stderr)
        return 2
    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    if "op60f9l1: mount_vendor.sh mounts" in src:
        print("partitionmanager.cpp already patched, skip")
        return 0

    if ANCHOR not in src:
        print("ERROR: anchor not found in " + path, file=sys.stderr)
        return 1

    src = src.replace(ANCHOR, PATCH + ANCHOR, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print("patched partitionmanager.cpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
