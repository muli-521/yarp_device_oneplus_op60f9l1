### YARP (TWRP 16.0) device tree for OnePlus Ace 5 Racing (op60f9l1)
=========================================

[简体中文](README_CN.md)

The OnePlus Ace 5 Racing (codenamed _"op60f9l1"_, model PLF110) is a performance-focused smartphone from OnePlus.

It was released in May 2025.

This tree builds **YARP** (Yet Another Recovery Project) — the TWRP-Test `twrp-16.0` branch with the LVGL GUI2 interface — as the recovery fragment inside the stock `vendor_boot` image.

## Device specifications

Basic   | Spec Sheet
-------:|:-------------------------
CPU     | Octa-core (4x Cortex-X4 up to 3.4 GHz + 4x Cortex-A720)
Chipset | MediaTek Dimensity 9400e (MT6989T, 4 nm)
GPU     | Immortalis-G720 MC12
Memory  | 12/16 GB LPDDR5X
Storage | 256/512 GB UFS 4.0
Shipped Android Version | 15 with ColorOS 15
Battery | 7100 mAh, 80W wired charging
Display | 1080 x 2392 pixels, 6.77 inches, 120 Hz AMOLED
Dimensions | 163.6 x 76.0 x 8.2 mm, 200 g

## Features

Configured in this tree (on-device validation in progress):

- [X] ADB / ADB sideload
- [X] Display (1080x2392, backlight control)
- [X] Touch (Synaptics S3910 / FocalTech FT3683G)
- [X] Fastbootd
- [X] Flashing (dynamic partitions, Virtual A/B)
- [X] MTP / USB-OTG
- [X] TEE decryption (Trustonic KeyMint 3 / Gatekeeper 1, FBE + metadata encryption)
- [ ] Vibrator / haptics (untested)

## Compile

First check out the TWRP-Test 16.0 source:

```
repo init --depth=1 -u https://github.com/TWRP-Test/platform_manifest_twrp_aosp.git -b twrp-16.0
repo sync -c -j$(nproc) --no-tags
```

Then add this project to `.repo/local_manifests/device.xml` (or `.repo/manifest.xml`):

```xml
<project path="device/oneplus/op60f9l1" name="muli-521/yarp_device_oneplus_op60f9l1" remote="github" revision="main" />
```

Finally execute these:

```
source build/envsetup.sh
export ALLOW_MISSING_DEPENDENCIES=true
lunch twrp_op60f9l1-bp2a-eng
m vendorbootimage -j$(nproc)
```

Pack the YARP recovery fragment into the stock `vendor_boot.img` (only the recovery fragment is replaced; platform fragment, DTB and AVB footer are preserved):

```
xz -dc stock/vendor_boot.img.xz > stock/vendor_boot.img
python3 device/oneplus/op60f9l1/tools/pack_vendor_boot.py \
  --stock stock/vendor_boot.img \
  --recovery out/target/product/op60f9l1/vendor_boot.img \
  --out vendor_boot_yarp.img
```

Or simply run the **Actions → Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1) → Run workflow** and download `vendor_boot_yarp.img` from the artifact.

## To use it:

```
fastboot flash vendor_boot_a vendor_boot_yarp.img
fastboot reboot recovery
```

(Use `vendor_boot_b` if your current slot is `b`; this device has no `recovery` partition.)

Restore stock:

```
fastboot flash vendor_boot_a stock/vendor_boot.img
```

Stock baseline: PLF110 16.0.8.302 (Android 16, kernel 6.1.157). Do not mix vendor_boot images from other firmware versions.
