# OnePlus Ace 5 Racing (PLF110 / op60f9l1) TWRP 移植手册

本目录是基于 ColorOS 15 实测固件与 scatter 生成的可编译设备树骨架，不是泛用模板。
所有偏移、分区大小、模块列表、TEE 文件名均来自本机固件。

## 0. 先看结论：这台机器实际是什么

当前基线是现有的 **Android 16 / ColorOS 16 dump**
（`/run/media/muli/Data/Administrator/Desktop/tool/images` + `ANI-DT-Forge`），
分区表用官方 ColorOS 15 包的 `MT6989_24825_Android_scatter.txt` 交叉核对
（两套系统的分区大小完全一致，仅 OTA 内容/内核不同）。

| 项目 | 实测值 | 来源 |
|---|---|---|
| 产品/型号 | PLF110 / OP60F9L1 / op60f9l1 / 内部 system 设备名 ossi | build.prop |
| 项目号 | 24825 (0x60f9) | getprop ro.boot.prjname, dtbo oplus_project |
| SoC | MT6989 (ro.soc.model=MT6989), 平台 mt6989, board k6989v2_64 | build.prop / DTB / scatter |
| 内核 | 6.1.157-android14-11-o-g30aad7550341, GKI | boot.img |
| Android | 16, SDK 36, first_api_level 35 | system/build.prop |
| OTA 版本 | PLF110_16.0.8.302(CN01) | persist.sys.oplus.ota_ver_display |
| Boot fingerprint | OnePlus/PLF110/OP60F9L1:16/UKQ1.231108.001/V.4ff06e1-2b85baa-2bc4a0f:user/release-keys | getprop |
| 分区布局 | A/B + Virtual A/B + dynamic super | 15 版 scatter + 16 版 lpdump 核对一致 |
| recovery 位置 | 无 recovery 分区；vendor_boot v4 的 type-2 recovery 分片 | vendor_boot.img |
| 屏幕 | 1080x2392, 120Hz, 背光 `/sys/class/leds/lcd-backlight/brightness` max 4095 | display.txt / dmesg |
| 触控 | Synaptics S3910 (BOE) 或 FocalTech FT3683G (Tianma) | cmdline, dtbo, modules |
| USB UDC | `11201000.usb0` (第二路 `11211000.usb1`) | init.mt6989.usb.rc / cmdline |
| TEE | Trustonic MobiCore (`mcDriverDaemon`, KeyMint 3 AIDL, Gatekeeper 1 AIDL) | vendor rc / VINTF |
| FBE | f2fs + metadata encryption (dm-default-key) + FBE v2 | fstab.mt6989 |

分区大小（来自 ColorOS 15 scatter，与 16 版 `partitions.json` 一致）：

| 分区 | 大小 | 说明 |
|---|---|---|
| boot_a/boot_b | 0x4000000 (64 MiB) | GKI kernel，无 ramdisk |
| init_boot_a/b | 0x800000 (8 MiB) | 一阶段 init |
| vendor_boot_a/b | 0x4000000 (64 MiB) | 本方案唯一要写的分区 |
| dtbo_a/b | 0x800000 (8 MiB) | 保持 stock，不动 |
| vbmeta_a/b, vbmeta_system_a/b, vbmeta_vendor_a/b | 0x800000 | 保持 stock，不动 |
| metadata | 0x49f8000 (73.97 MiB) | 加密密钥目录 |
| persist | 0x3000000 (48 MiB) | Trustonic registry + keybox |
| super | 0x369200000 (13968 MiB) | 动态分区 |
| userdata | 0x180000000 (3072 MiB，scatter 值；实际容量按机内为准) | f2fs + 加密 |
| recovery | **不存在** | 不要执行 fastboot flash recovery |

> **版本匹配警告**：vendor_boot platform 分片里的 `.ko` 必须和手机当前
> boot.img 的内核版本一致。当前基线是 Android 16 / kernel 6.1.157（271 个 .ko，
> platform 42,170,624 B + recovery 13,209,100 B）。ColorOS 15 是 kernel 6.1.157
> （271 个 .ko），DTB 也不同（16: sha256 914bd77c...，15: 4e17af02...），不能混用。
> 如果手机当前不是 16.0.8.302，请对当前版本的 `vendor_boot.img` 重跑
> `tools/extract_prebuilts.py --images <当前IMAGES> --vendor-root <vendor.img根目录> --odm-root <odm.img根目录>`，
> 再重新打包；设备树代码不用改。取 vendor/odm 文件可用
> `fsck.erofs --extract=<目录> vendor.img`（erofs-utils）。

版本选择：推荐 **`twrp-16.0`**（`TWRP-Test/platform_manifest_twrp_aosp` 的 `twrp-16.0` 分支）。
理由：
1. TWRP 12.1 没有 vendor_boot v4 独立 recovery fragment 支持（该支持 2022 年才进 android-13 分支）。
2. 这台机器使用 AIDL KeyMint 3 / Gatekeeper 1；TWRP 12.1 只认 HIDL keymaster，解密不可能工作。
3. TWRP 16.0 同时兼容 Android 15/16 的 AIDL KeyMint；`twrp-14.1/15` 可用于点亮显示/adb，但解密要自行 backport。

## 1. 阶段一：从官方固件提取镜像

### 1.1 OTA zip / payload.bin

```bash
mkdir -p ~/plf110/images && cd ~/plf110
unzip -p /path/PLF110domestic_*.zip payload.bin > payload.bin
# 只解需要的分区，省时间
payload-dumper-go -o images \
  -p boot,init_boot,vendor_boot,dtbo,vbmeta,vbmeta_system,vbmeta_vendor \
  payload.bin
```

如果拿到的是 `super.img`：

```bash
lpunpack --slot=0 super.img super_out
# ColorOS 15 的 scatter 在 `IMAGES/MT6989_24825_Android_scatter.txt`
```

`.ofp` 是 OPPO/OnePlus 的加密容器，不是标准 payload。可使用 ColorOSAssist / ofp 解密工具
先转成 payload.bin 或 raw images；本机 `ROM/PLF110domestic_11_15.0.2.104CN01_.../IMAGES` 已经是解好的镜像（带 scatter）：
`boot.img 67M, init_boot.img 8.4M, vendor_boot.img 67M, dtbo.img 1.2M, vbmeta.img 8.2K`。

### 1.2 验证镜像（重要）

```bash
cd ~/plf110/images
unpack_bootimg --boot_img boot.img --format info
# kernel_size 17266299, ramdisk 0, header v4, cmdline 空
unpack_bootimg --boot_img init_boot.img --format info
# kernel 0, ramdisk 3269382, header v4
python3 device/oneplus/op60f9l1/tools/vboot_v4.py info vendor_boot.img
avbtool info_image --image vendor_boot.img | head -25
avbtool info_image --image vbmeta.img | head -45
```

`vendor_boot.img` 实测结果：

```
magic/version : VNDRBOOT / v4
page_size     : 4096
kernel_addr   : 0x40000000
ramdisk_addr  : 0x66f00000
tags_addr     : 0x47c80000
dtb_addr      : 0x47c80000
dtb_size      : 462472
vendor_ramdisk_size : 55379724
bootconfig_size     : 0
cmdline       : bootopt=64S3,32N2,64N2
offsets       : ramdisk=0x1000 dtb=0x34d2000 table=0x3543000 bootconfig=0x3544000
logical size  : 55853056
AVB           : hash footer, algorithm NONE, partition_size=67108864,
                salt=36166059c739cc01a04302349ca6d698,
                vbmeta at 0x3544000 (640 bytes), footer 64 bytes at end
ramdisk table :
  #0 type=1 PLATFORM name=""      offset=0x0       size=42170624  lz4 legacy
  #1 type=2 RECOVERY name="recovery" offset=0x2837900 size=13209100 lz4 legacy
```

为什么 `twrpdtgen` 报 `AIK extraction failed`：它按 boot/recovery 单 ramdisk 解析，
不接受 v4 的 ramdisk table + 两个 fragment；且这里 boot.img 的 ramdisk 为 0。
不要修 AIK，直接用 `vboot_v4.py` 或本目录 `extract_prebuilts.py`。

## 2. 阶段二：vendor_boot v4 结构与 BoardConfig 映射

### 2.1 结构

```
[0x0000] vendor_boot_img_hdr_v4 (2128 bytes, padded to 4096)
[0x1000] vendor_ramdisk section (55379724 bytes) = 所有 fragment 顺序拼接
           fragment #0 PLATFORM 42,170,624 bytes @ 0x0
           fragment #1 RECOVERY 13,209,100 bytes @ 0x2837900
[0x34d2000] dtb section 462,472 bytes
[0x3543000] vendor_ramdisk_table (2 * 108 = 216 bytes, padded to 4096)
[0x3544000] bootconfig (0 bytes)
[0x3544000] AVB vbmeta (640 bytes), 后面 0 填充到 64MiB - 64
[0x3ffffc0] AVB footer (64 bytes)
```

头部字段偏移（小端）：

| offset | 字段 | 值 |
|---|---|---|
| 0x00 | magic[8] | `VNDRBOOT` |
| 0x08 | header_version | 4 |
| 0x0c | page_size | 4096 |
| 0x10 | kernel_addr | 0x40000000 |
| 0x14 | ramdisk_addr | 0x66f00000 |
| 0x18 | vendor_ramdisk_size | 0x34d1f0c (55379724) |
| 0x1c | cmdline[2048] | `bootopt=64S3,32N2,64N2` |
| 0x81c | tags_addr | 0x47c80000 |
| 0x820 | name[16] | 空 |
| 0x830 | header_size | 0x850 (2128) |
| 0x834 | dtb_size | 0x70e48 (462472) |
| 0x838 | dtb_addr (u64) | 0x47c80000 |
| 0x840 | vendor_ramdisk_table_size | 216 |
| 0x844 | vendor_ramdisk_table_entry_num | 2 |
| 0x848 | vendor_ramdisk_table_entry_size | 108 |
| 0x84c | bootconfig_size | 0 |

每个 table entry（108 字节）：`ramdisk_size u32, ramdisk_offset u32, ramdisk_type u32,
ramdisk_name[32], board_id[16] u32`。type: 1=PLATFORM, 2=RECOVERY, 3=DLKM。

注意：
- `dtb` 段不是裸 FDT，而是另一个 `dt_table_header`（magic `d7b7ab1e`, 1 个 entry），
  里面才是 462408 字节的 MT6989 FDT。`prebuilt/dtb/op60f9l1.dtb` 必须原样保留这层包装。
- `dtbo.img` 是 5 个 overlay（id 0..4）。`dtbo_0`/`dtbo_1` 的 `oplus_project`
  是 `0x60f9`（24825），`dtbo_2..4` 是别的项目。`ro.boot.dtbo_idx=0`，所以
  PLF110 用 `dtbo_0`。TWRP 不需要重编 dtbo，不要覆盖它。
- `bootconfig_size=0`。`/proc/cmdline` 里的大段参数来自 DTB `chosen/bootargs` + LK 追加
  （`oplus_bsp_tp_custom.dsi_display0=...`、`touch_panel0=...`、`androidboot.hardware=mt6989` 等），
  不在 vendor_boot header 里。因此 `BOARD_KERNEL_CMDLINE` 只写 `bootopt=64S3,32N2,64N2`，
  千万不要把 `/proc/cmdline` 整个塞进去。
- `vbmeta.img` 的 chain 包含 `boot`、`vbmeta_system`、`vbmeta_vendor`；解锁 BL 后为 orange 状态。
  vendor_boot 自身是 unsigned hash footer（algorithm NONE），替换 fragment 后可以本地重算，
  不需要私钥。

### 2.2 GKI 模块与 recovery 专用加载表

platform 分片里 `/lib/modules` 有 276 个文件（271 个 .ko），不只是 GKI 公共模块，还带：
`aa600_p_3_a0025_vdo_panel.ko`、`aa600_p_7_a0025_vdo_panel.ko`、
`oplus_bsp_synaptics_tcm2.ko`、`oplus_bsp_tp_ft3683g.ko`、`oplus_bsp_tp_syna_common.ko`、
`oplus_bsp_tp_tcm_S3910.ko`、`oplus_bsp_tp_focal_common.ko`、`oplus_ft3683g.ko`、
`oplus_hbp_core.ko`、`aw8697.ko` 等。

关键发现：platform 分片里还有 `modules.load` 和 **`modules.load.recovery`**。
后者是原厂 recovery 专用模块表，显式加载：
`oplus_bsp_tp_focal_common / oplus_bsp_tp_ft3683g / oplus_bsp_tp_syna_common /
oplus_bsp_tp_tcm_S3910 / oplus_ft3683g / oplus_hbp_core / oplus_bsp_synaptics_tcm2 /
oplus_chg_v2 / aw8697 / haptic ...`。
这就是原厂 recovery 能亮屏、能触摸的原因。**保留 platform 分片 = 保留显示/触控模块**。

GKI 处理原则：
- 内核在 `boot.img`（kernel 17,266,299 bytes, lz4），不要重编；`TARGET_NO_KERNEL := true`，
  `BOARD_USES_GENERIC_KERNEL_IMAGE := true`。
- 使用 stock `boot.img` 内核时，模块必须用这份 dump 里的 `.ko`（vermagic 6.1.157-android14-11）。
- 若以后要换自己编译的 OnePlusOSS 内核，需要同时替换所有 vendor modules，否则 display/touch 全部 probe 失败。

### 2.3 变量对照表

| BoardConfig 变量 | 值 | 依据 |
|---|---|---|
| `TARGET_NO_KERNEL` | `true` | GKI，内核在 boot.img |
| `BOARD_USES_GENERIC_KERNEL_IMAGE` | `true` | GKI 2.0 |
| `BOARD_BOOT_HEADER_VERSION` | `4` | header_version=4 |
| `BOARD_KERNEL_PAGESIZE` | `4096` | page_size |
| `BOARD_KERNEL_BASE` | `0x00000000` | 偏移直接等于 header 地址 |
| `--kernel_offset` | `0x40000000` | kernel_addr |
| `--ramdisk_offset` | `0x66f00000` | ramdisk_addr |
| `--tags_offset` | `0x47c80000` | tags_addr |
| `--dtb_offset` | `0x47c80000` | dtb_addr |
| `BOARD_KERNEL_CMDLINE` | `bootopt=64S3,32N2,64N2` | header cmdline |
| `BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE` | `67108864` | partitions.json |
| `BOARD_PREBUILT_DTBIMAGE_DIR` | `device/oneplus/op60f9l1/prebuilt/dtb` | 含 462472 字节 dt_table 段 |
| `BOARD_RAMDISK_USE_LZ4` | `true` | 原厂是 lz4 legacy，且 64MiB 空间紧 |
| `BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT` | `true` | recovery 资源进 vendor_boot |
| `BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT` | `true` | 生成 type=2 name=recovery 独立分片 |
| `BOARD_USES_RECOVERY_AS_BOOT` | **不设置** | boot.img 没有 ramdisk |
| `TARGET_NO_RECOVERY` | `true` | 无 recovery 分区 |
| `BOARD_AVB_ENABLE` | `false` | 最终镜像由 pack 脚本重建 AVB hash footer |

`BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT` 与
`BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT` 必须同时为 true，且 header version=4；
同时 `BOARD_VENDOR_RAMDISK_FRAGMENTS` 不能再包含 `recovery`，否则 build 直接报错。

## 3. 阶段三：设备树目录与核心文件

```
device/oneplus/op60f9l1/
├── AndroidProducts.mk
├── BoardConfig.mk
├── device.mk
├── twrp_op60f9l1.mk
├── recovery.fstab
├── recovery/root/
│   ├── init.recovery.mt6989.rc
│   ├── init.recovery.trustonic.rc
│   ├── odm/firmware/tp/24825/              # 触控固件/配置 27 个文件
│   └── vendor/
│       ├── bin/mcDriverDaemon
│       ├── bin/hw/android.hardware.gatekeeper-service.trustonic
│       ├── bin/hw/android.hardware.security.keymint@3.0-service.trustonic
│       ├── lib64/                          # 8 个 TEE/KeyMint 依赖库
│       ├── app/mcRegistry/                 # 24 个 vendor TA 容器
│       └── etc/
│           ├── ueventd.rc
│           └── vintf/manifest.xml + manifest/*.xml
├── prebuilt/
│   ├── dtb/op60f9l1.dtb                    # stock vendor_boot dtb 段 462472B
│   └── platform/
│       ├── first_stage_ramdisk/fstab.mt6989
│       └── lib/modules/                    # 276 个 stock 文件（含 modules.load.recovery）
├── tools/
│   ├── extract_prebuilts.py
│   ├── pack_vendor_boot.py
│   └── vboot_v4.py
└── README.md
```

### 3.1 AndroidProducts.mk / twrp_op60f9l1.mk

```make
PRODUCT_MAKEFILES := $(LOCAL_DIR)/twrp_op60f9l1.mk
COMMON_LUNCH_CHOICES := twrp_op60f9l1-bp2a-eng
```

```make
DEVICE_PATH := device/oneplus/op60f9l1
PRODUCT_DEVICE := op60f9l1
PRODUCT_NAME := twrp_op60f9l1
PRODUCT_BRAND := OnePlus
PRODUCT_MODEL := PLF110
PRODUCT_MANUFACTURER := OnePlus
PRODUCT_SHIPPING_API_LEVEL := 35
$(call inherit-product, $(DEVICE_PATH)/device.mk)
```

完整内容见目录内文件。

### 3.2 BoardConfig 关键段（完整值以文件为准）

```make
TARGET_NO_KERNEL := true
BOARD_USES_GENERIC_KERNEL_IMAGE := true
TARGET_NO_RECOVERY := true
BOARD_BOOT_HEADER_VERSION := 4
BOARD_KERNEL_PAGESIZE := 4096
BOARD_KERNEL_BASE := 0x00000000
BOARD_KERNEL_CMDLINE := bootopt=64S3,32N2,64N2
BOARD_MKBOOTIMG_ARGS += --header_version 4 --pagesize 4096 \
    --kernel_offset 0x40000000 --ramdisk_offset 0x66f00000 \
    --tags_offset 0x47c80000 --dtb_offset 0x47c80000 --board ""
BOARD_PREBUILT_DTBIMAGE_DIR := $(DEVICE_PATH)/prebuilt/dtb
BOARD_INCLUDE_DTB_IN_BOOTIMG := true
BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE := 67108864
BOARD_RAMDISK_USE_LZ4 := true
BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT := true
BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT := true
BOARD_AVB_ENABLE := false
```

Crypto / display / TWRP：

```make
TW_INCLUDE_CRYPTO := true
TW_INCLUDE_CRYPTO_FBE := true
TW_INCLUDE_FBE_METADATA_DECRYPT := true
TW_USE_FSCRYPT_POLICY := 2
TW_USE_DMCTL := true
BOARD_USES_METADATA_PARTITION := true

TARGET_RECOVERY_PIXEL_FORMAT := BGRA_8888
TW_BRIGHTNESS_PATH := "/sys/class/leds/lcd-backlight/brightness"
TW_MAX_BRIGHTNESS := 4095
TW_DEFAULT_BRIGHTNESS := 2048
TW_FRAMERATE := 120
TW_SCREEN_BLANK_ON_BOOT := false
TW_NO_SCREEN_BLANK := true

TW_DEVICE_VERSION := op60f9l1
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery.fstab
TARGET_RECOVERY_DEVICE_DIRS += $(DEVICE_PATH)
TW_INCLUDE_FASTBOOTD := true
TW_INCLUDE_RESETPROP := true
TW_EXCLUDE_APEX := true
TW_EXCLUDE_TWRPAPP := true
```

`TW_SCREEN_BLANK_ON_BOOT := false` 和 `TW_NO_SCREEN_BLANK := true` 是首亮调试值；
确认显示正常后可恢复 TWRP 默认。

### 3.3 device.mk 关键点

- 用 `core_64_bit_only.mk` + `base.mk` + `ramdisk_stub.mk` + `emulated_storage.mk` + `vendor/twrp/config/common.mk`。
- `PRODUCT_COPY_FILES += $(call find-copy-subdir-files,*,$(DEVICE_PATH)/prebuilt/platform,$(TARGET_COPY_OUT_VENDOR_RAMDISK))`
  把 `fstab.mt6989` 和 276 个模块复制进 platform vendor ramdisk。这是 `m vendorbootimage` 能生成可用
  platform 分片的前提。
- `AB_OTA_UPDATER := true`，`PRODUCT_VIRTUAL_AB_OTA := true`，`PRODUCT_VIRTUAL_AB_COMPRESSION := true`，
  `AB_OTA_PARTITIONS` 列出所有逻辑分区 + boot 链。
- `PRODUCT_BUILD_BOOT_IMAGE := false`、`PRODUCT_BUILD_INIT_BOOT_IMAGE := false`，只生成 vendor_boot/recovery 资源。
- 包：`fastbootd`、`snapuserd.recovery`、`update_engine_sideload`、`android.hardware.boot-V1-ndk.recovery` 等。

### 3.4 recovery.fstab

采用 TWRP 支持的 v2 + v1 混合格式：
- super 逻辑分区用 v2 行：`system /system erofs ro wait,slotselect,logical`（erofs + ext4 各一行）。
- `/dev/block/by-name/metadata` → `/metadata` f2fs。
- `/data` 保留原厂全部 f2fs 选项与加密标志：

```
/dev/block/by-name/userdata /data f2fs noatime,nosuid,nodev,discard,noflush_merge,fsync_mode=nobarrier,reserve_root=134217,resgid=1065,inlinecrypt wait,check,formattable,quota,latemount,resize,reservedsize=128m,checkpoint=fs,fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized,keydirectory=/metadata/vold/metadata_encryption,fsverity,fscompress,sysfs_path=/sys/devices/platform/soc/112b0000.ufshci
```

- `persist` 挂到 `/mnt/vendor/persist`（TEE 需要）。
- `oplusreserve2` 映射 `/cache`（原厂 recovery 也是这么用）。
- 没有 `/recovery` 条目，没有 `recovery` 分区。
- USB OTG：`/devices/platform/soc/11201000.usb0/11200000.xhci*`。
- 注意：上面 `/data` 行来自原厂，原厂 fstab **没有 `metadata_encryption=` 字段**。
  这是后面解密可能踩的坑，见 4.2。

### 3.5 recovery/root/init.recovery.mt6989.rc

TWRP 会按 `ro.hardware=mt6989` 自动 import 此文件。核心动作：

```rc
import /init.recovery.trustonic.rc

on early-init
    exec u:r:init:s0 root root -- /system/bin/toybox setenforce 0

on init
    setprop sys.usb.configfs 1
    setprop sys.usb.controller "11201000.usb0"
    setprop vendor.usb.controller "11201000.usb0"
    symlink /dev/block/mapper/pl_a /dev/block/by-name/preloader_raw_a
    symlink /dev/block/mapper/pl_b /dev/block/by-name/preloader_raw_b

on fs
    mkdir /mnt/vendor/persist 0771 system system
    mount ext4 /dev/block/by-name/persist /mnt/vendor/persist noatime nosuid nodev noauto_da_alloc nodelalloc commit=1
    mkdir /mnt/vendor/persist/mcRegistry 0771 system system
    mkdir /mnt/vendor/persist/keybox 0771 system system
    chown system system /dev/mobicore
    chmod 0600 /dev/mobicore
    chown system system /dev/mobicore-user
    chmod 0660 /dev/mobicore-user
    chown system system /dev/t-base-tui
    chmod 0660 /dev/t-base-tui

on property:twrp.storage.ready=1
    start mobicore

on property:ro.vendor.trustonic.ready=true
    start vendor.keymint-trustonic
    start vendor.gatekeeper-default

on boot
    setprop sys.usb.config adb
```

`init.recovery.trustonic.rc` 内声明 `mobicore`（完整 stock `-r` 容器列表）、
`vendor.keymint-trustonic`、`vendor.gatekeeper-default` 三个 service，初始 `disabled`，
由上面的属性触发。完整内容见文件。

## 4. 阶段四：MT6989 / 天玑专属适配

### 4.1 必须放进 recovery/root 的 TEE / FBE blobs

Trustonic 方案不是 `/dev/tee0 + tee-supplicant`，而是：
- 内核模块：`mcDrvModule-ffa.ko`、`teeperf.ko`（在 stock platform 的 `modules.load.recovery` 里已加载）
- 用户态守护进程：`/vendor/bin/mcDriverDaemon`
- 设备节点：`/dev/mobicore` (0600 system:system)、`/dev/mobicore-user` (0660 system:system)、`/dev/t-base-tui` (0660)
- 共享库：`libMcClient.so`、`libTEClient` 相关（这里依赖闭包见下）
- TA 容器：`/vendor/app/mcRegistry/*.drbin|*.tlbin|*.tabin`
- Registry 目录：`/mnt/vendor/persist/mcRegistry`（可写）
- Keybox：`/mnt/vendor/persist/keybox/attest_keybox.so`（原厂 persist 自带）

本设备树已放入 `recovery/root/vendor/` 的最小闭包（从 `local_blobs_op60f9l1.tar` 提取）：

| 类别 | 文件 |
|---|---|
| 可执行 | `vendor/bin/mcDriverDaemon` |
| HAL | `vendor/bin/hw/android.hardware.gatekeeper-service.trustonic`，`vendor/bin/hw/android.hardware.security.keymint@3.0-service.trustonic` |
| 库 | `vendor/lib64/libMcClient.so`, `libsecurity_event_dcs.so`, `vendor.oplus.hardware.commondcs-V1-ndk.so`, `android.hardware.gatekeeper-V1-ndk.so`, `android.hardware.security.keymint-V3-ndk.so`, `android.hardware.security.secureclock-V1-ndk.so`, `android.hardware.security.sharedsecret-V1-ndk.so`, `android.hardware.security.rkp-V3-ndk.so` |
| 容器 | `vendor/app/mcRegistry/` 全部 24 个文件（020f.., 0512.., 0609.., 0706.., 0715.., 0717.., 0721.., 0804.., 0805.., 0811.., 4018.., 5020.., abcd.., e97c.. 等） |
| 配置 | `vendor/etc/ueventd.rc`，`vendor/etc/vintf/manifest.xml` + 4 个 trustonic manifest 片段 |

运行时这些路径如何生效：
- TWRP 挂载真实 `/vendor`、`/odm` 之前，使用 recovery ramdisk 里的副本；
- 挂载之后，使用真实分区里的完整文件（真实 vendor 有比 dump 里更多的 mcRegistry 容器）。
- 所以 `mobicore` 在 `twrp.storage.ready=1` 才启动，此时 /vendor、/odm 已挂载，`-r` 列表里的
  29 个 vendor 容器 + 5 个 odm 容器都能找到。若启动过早会报文件缺失但通常不致命。
- keymint 还需要 `/mnt/vendor/persist/keybox/attest_keybox.so`，所以 persist 必须先挂载。

VINTF 很关键：ServiceManager 启动时只读一次 manifest。
必须让 `/vendor/etc/vintf/manifest.xml` 里出现：
`android.hardware.gatekeeper/IGatekeeper/default`（version 1）、
`android.hardware.security.keymint/IKeyMintDevice/default`（version 3）、
`IRemotelyProvisionedComponent/default`、`secureclock/ISecureClock/default`、
`sharedsecret/ISharedSecret/default`。
本目录已提供合并好的最小 `manifest.xml`，同时保留 4 个 stock 片段。

验证命令（TWRP 起来后）：

```bash
adb shell 'ls -l /dev/mobicore* /dev/t-base-tui'
adb shell 'ps -A | grep -E "mobicore|mcDriver|keymint|gatekeeper"'
adb shell 'getprop ro.vendor.trustonic.ready'
adb shell 'dmesg | grep -iE "mobicore|t-base|trustonic|tee"'
adb shell 'logcat -b all -d | grep -iE "keymint|gatekeeper|trustonic|mobicore"'
```

### 4.2 /data 解密

配置：`TW_INCLUDE_CRYPTO=true`、`TW_INCLUDE_CRYPTO_FBE=true`、
`TW_INCLUDE_FBE_METADATA_DECRYPT=true`、`TW_USE_FSCRYPT_POLICY=2`、`TW_USE_DMCTL=true`、
`BOARD_USES_METADATA_PARTITION=true`、`ro.hardware.gatekeeper=trustonic`、
`ro.crypto.volume.filenames_mode=aes-256-cts`。

本机 fstab 的实际形态（和很多高通/老 MTK 不同）：

```
fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized,
keydirectory=/metadata/vold/metadata_encryption,
...
```

① 没有 `metadata_encryption=`；② 有 `keydirectory` + `latemount`；③ 整盘是 dm-default-key，
明文 f2fs 在 dm 层之下。已知同代 MTK（天玑 7400/9400，Android 15/16）在第三方 recovery 里的坑：
只认 `metadata_encryption=` 的实现会以为没加密，直接 mount 裸 userdata，得到 EINVAL。
排查时先确认裸分区是否密文：

```bash
adb shell 'mkdir -p /mnt/t; mount -t f2fs -o ro,norecovery /dev/block/by-name/userdata /mnt/t'
adb shell 'dmesg | tail -20'
# 若出现 F2FS-fs: Magic Mismatch + mount Invalid argument => userdata 是 dm-default-key 密文
adb shell 'ls -l /metadata/vold/metadata_encryption'
# 正常应有 encrypted_key / keymaster_key_blob / secdiscardable / version
adb shell 'dmctl list'
```

如果 TWRP 16 默认解密流程卡住：
1. 先确保 `status` 不是 keymint/gatekeeper 没起来（先解决 4.1）。
2. 再看 `recovery.log` 里的 `Setup_Data_Partition`、`fscrypt_initialize_systemwide_keys`、
   `Failed to decrypt data`、`metadata_encryption`。
3. 可尝试在 `recovery.fstab` 的 userdata 行 `fileencryption=` 后加
   `,metadata_encryption=aes-256-xts:aes-256-cts` 做实验（只改 recovery fstab，不改系统分区），
   看是否走 dm-default-key + KeyMint 解 `encrypted_key`；若仍失败，需要给 TWRP 的
   `twrp/crypto` 打补丁：当 fstab 无 `metadata_encryption` 但 `keydirectory` 目录存在
   `encrypted_key` 时，按 aes-256-xts 走 dm-default-key。
4. 确认 `/metadata` 可读写、persist 为 rw；keybox 可读。

### 4.3 显示

- 分辨率 1080x2392，120Hz；面板由 `aa600_p_3_a0025_vdo_panel.ko` 驱动（或 p_7），
  由 LK 的 `oplus_bsp_tp_custom.dsi_display0=...` 选择。
- 背光节点 `/sys/class/leds/lcd-backlight/brightness`，max 4095（不是
  `/sys/class/backlight/...`，这是 MTK 常见差异）。
- 先保持 stock platform 分片 → 模块自动加载；TWRP 直接通过 fbdev/DRM 画图。
- `TARGET_RECOVERY_PIXEL_FORMAT` 用 `BGRA_8888`（原厂 `ro.minui.pixel_format=BGRA_8888`）。
  如果颜色红蓝互换，改 `RGBX_8888`；如果花屏，试 `RGBA_8888`。

### 4.4 触控

- 两种模组：Synaptics S3910（BOE，`FW_S3910_BOE*.img`）与 FocalTech FT3683G（Tianma，
  `FW_FT3683G_TIANMA*.img`）。当前 cmdline 指向 `s3910:boe`。
- 驱动模块在 platform 分片，`modules.load.recovery` 已包含；本树又把
  `/odm/firmware/tp/24825` 全部文件（27 个，约 3.8MB 未压缩）放进 recovery/root，
  这样 /odm 还没挂载时也能加载固件。
- 原厂触控还带 `odm/bin/touchDaemon` 与 `vendor-oplus-hardware-touch-V2-service`；
  TWRP 里通常只需要内核 input 事件，不需要 full HAL。若需要原厂手势/边缘触控再补。
- 如果触摸无反应：
  `adb shell getevent -pl`（找 `touchpanel` / event3）、`cat /proc/bus/input/devices`、
  `lsmod | grep -E "s3910|synaptics|ft3683|hbp|oplus_bsp_tp"`、
  `dmesg | grep -iE "touch|s3910|synaptics|ft3683|hbp"`。

### 4.5 USB / ADB / MTP / OTG

- UDC：`11201000.usb0`；第二路 `11211000.usb1`。`sys.usb.configfs=1`、`sys.usb.controller` 必须设对。
- 原厂 recovery 用 `configfs` + functionfs：`ffs.adb`、`ffs.mtp`、`ffs.ptp`、`ffs.fastboot`。
- ADB：本树没有 `TW_EXCLUDE_DEFAULT_USB_INIT`，用 TWRP 自带 USB init，再在 `on boot` 设
  `sys.usb.config adb`。stock recovery 的 `init.mt6989.usb.rc` 不会执行（TWRP 不跑 vendor init）。
- 如果 `adb` 不出现：`adb devices -l`、PC `lsusb` 看是否有 `18d1:...`；
  TWRP 内 `getprop sys.usb.config sys.usb.state sys.usb.controller sys.usb.configfs`，
  `ls /config/usb_gadget/g1`，`cat /sys/class/udc/11201000.usb0/state`，
  `ps -A | grep adbd`，`dmesg | grep -i usb`。
- MTP：需要 TWRP 的 MTP 实现 + `ffs.mtp` functionfs；等 ADB 稳定后再加
  `TW_EXCLUDE_DEFAULT_USB_INIT := true` 和自定义 `init.recovery.usb.rc`（可参考 dash mt6991 的写法，
  但把 controller 换成 `11201000.usb0`）。首亮阶段不要同时改 USB 和显示。
- OTG：fstab 已给 `11201000.usb0/11200000.xhci*` 的 voldmanaged 条目；内核 `xhci-mtk-hcd-v2.ko`
  在 platform 模块里。需要 `TW_USE_EXTERNAL_STORAGE` 或 `voldmanaged` 正常工作后再验证。

### 4.6 短焦指纹

指纹在 TWRP 里**不是解密必需**（TWRP 用 PIN/图案/密码解密 FBE）。该机指纹 HAL 是
`odm/bin/hw/vendor.oplus.hardware.biometrics.fingerprint@2.1-service_uff`，依赖
`odm/lib64` 一批库、`/dev/fingerprint_dev`、`/mnt/vendor/persist/fingerprint` 等。
首亮阶段不要加；若以后要在 TWRP 里支持指纹解锁，建议作为独立阶段，按依赖闭包补
`odm/bin/hw`、`odm/lib64`、`odm/etc/init` 与 persist 权限，并注意 optical 指纹需要
`/sys/kernel/oplus_display/hbm` 亮屏控制。

### 4.7 为什么不会因为没有 recovery 分区而打包失败

常见报错：`No recovery partition found`、`BOARD_USES_RECOVERY_AS_BOOT` 与 GKI 冲突、
或 `BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT` 需要 header v4/MOVE 标志。
本树的处理：
- 不设 `BOARD_USES_RECOVERY_AS_BOOT`；
- 设 `TARGET_NO_RECOVERY := true`；
- 设 `BOARD_BOOT_HEADER_VERSION := 4`；
- 同时设 `BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT := true` 与
  `BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT := true`；
- 构建目标是 `m vendorbootimage`（不是 `m recoveryimage`；不要找 `recovery` 分区）；
- 最终产物不是 `recovery.img`，而是 `vendor_boot_twrp.img`，刷到 `vendor_boot_a` 或 `vendor_boot_b`。

## 5. 阶段五：编译、产物与首次刷入

### 5.1 主机依赖

Ubuntu 22.04/24.04，建议 16 核 / 32GB RAM / 250GB 以上空闲空间：

```bash
sudo apt-get update
sudo apt-get install -y bc bison build-essential flex git-lfs gperf lib32z1-dev \
  libelf-dev libssl-dev libxml2-utils lz4 lzop repo rsync squashfs-tools \
  unzip xsltproc zip zlib1g-dev python3
```

### 5.2 拉源码、放设备树、编译

```bash
mkdir -p ~/twrp && cd ~/twrp
repo init --depth=1 -u https://github.com/TWRP-Test/platform_manifest_twrp_aosp.git -b twrp-16.0
repo sync -c -j$(nproc) --no-tags

mkdir -p device/oneplus
cp -a /path/to/2026-12-20.../device/oneplus/op60f9l1 device/oneplus/op60f9l1

source build/envsetup.sh
export ALLOW_MISSING_DEPENDENCIES=true
export BUILD_BROKEN_MISSING_REQUIRED_MODULES=true
lunch twrp_op60f9l1-bp2a-eng
m -j$(nproc) vendorbootimage
```

如果 `lunch` 提示组合不存在，执行 `lunch` 查看可选名称（不同 TWRP 分支后缀可能是
`twrp_op60f9l1-eng`）；`AndroidProducts.mk` 里已写 `twrp_op60f9l1-bp2a-eng`。

产物：
- `out/target/product/op60f9l1/vendor_boot.img`（AOSP 原生重打包版本）
- `out/target/product/op60f9l1/recovery/root/`（TWRP recovery root，可直接检查文件）
- `out/target/product/op60f9l1/obj/PACKAGING/vendor_boot_intermediates/...`

### 5.3 用 stock vendor_boot 重打包（推荐，风险最低）

即使 `m vendorbootimage` 成功，也建议用它只取 TWRP recovery 分片，再注入原厂
`vendor_boot.img`，这样 platform 分片、DTB、header 几何、bootconfig、分区大小完全不动：

```bash
cd ~/twrp
STOCK=~/plf110/images/vendor_boot.img
python3 device/oneplus/op60f9l1/tools/pack_vendor_boot.py --stock "$STOCK" --selftest

python3 device/oneplus/op60f9l1/tools/pack_vendor_boot.py \
  --stock "$STOCK" \
  --recovery out/target/product/op60f9l1/vendor_boot.img \
  --out out/target/product/op60f9l1/vendor_boot_twrp.img
```

工具行为：
1. 校验 stock 是 v4，取原 recovery 分片大小和 platform 分片；
2. 从 TWRP 产物里取 type=2 fragment（如果给的是 `recovery.img` 则解包其 ramdisk）；
3. 保持 fragment #0 字节不变，只替换 fragment #1，重算 `vendor_ramdisk_size` 和 table；
4. 按 4096 对齐 DTB、table、bootconfig，pad 到 67,108,864 字节；
5. 用 `avbtool add_hash_footer --partition_name vendor_boot --salt <stock salt> --algorithm NONE --prop fingerprint`
   重建 unsigned AVB hash footer。

已实测：对 ColorOS 15 stock 镜像做 `--selftest`，重建的 55,853,056 字节逻辑内容逐字节一致，
AVB digest 仍为 `340e0fe5e8f24355e39a6e937117b46db3498e5417dcf00612dc55ac9efa5919`。
本机 avbtool 是 1.4.0，stock 是 1.2.0，vbmeta 的 Release String 两字节不同，不影响校验。

校验最终包：

```bash
python3 device/oneplus/op60f9l1/tools/vboot_v4.py info out/target/product/op60f9l1/vendor_boot_twrp.img
avbtool info_image --image out/target/product/op60f9l1/vendor_boot_twrp.img | sed -n '1,24p'
```

必须看到：v4、page 4096、分片 #0 仍为 42,170,624 字节、分片 #1 是新 TWRP 分片（压缩后建议 < 24MB）、
dtb_size 462,472、总大小 67,108,864、AVB `Partition Name: vendor_boot` 且
`Original image size` 跟随新镜像。

### 5.4 首次刷入的安全流程

前提：BL 已解锁（dump 显示 `ro.boot.vbmeta.device_state=unlocked`, orange）。

```bash
# 1) 确认设备、槽位、分区大小；保存 stock 镜像到 PC
fastboot devices
fastboot getvar current-slot
fastboot getvar partition-size:vendor_boot_a
fastboot getvar partition-size:vendor_boot_b
# 期望都输出 0x4000000 (67108864)

# 2) 备份当前槽的两个关键分区（用已 root 的 Android 或 EDL 读分区）
adb shell su -c 'dd if=/dev/block/by-name/vendor_boot_a of=/sdcard/vendor_boot_a.bak.img'
adb shell su -c 'dd if=/dev/block/by-name/boot_a of=/sdcard/boot_a.bak.img'
adb pull /sdcard/vendor_boot_a.bak.img .
adb pull /sdcard/boot_a.bak.img .

# 3) 只刷当前槽的 vendor_boot_a（不要用 fastboot flash recovery，不存在该分区）
fastboot flash vendor_boot_a out/target/product/op60f9l1/vendor_boot_twrp.img
# 或：fastboot --slot=a flash vendor_boot out/.../vendor_boot_twrp.img

# 4) 进入 recovery：先试命令；不行就用按键（Power + Vol Down，具体以机型为准）
fastboot reboot recovery
# 或 adb reboot recovery（系统内）；或关机后长按 Power + Vol Down 直到出现 logo
```

安全原则：
- 第一次**只刷一个槽**（当前槽，例如 a）；另一个槽保留 stock，随时 `fastboot --set-active=b` 回退。
- 不要先刷 `boot`、`init_boot`、`vbmeta`、`dtbo`；本方案不动它们。
- 不要在没备份 stock `vendor_boot.img` 的情况下刷。
- 不要尝试 `fastboot boot vendor_boot_twrp.img`：`fastboot boot` 只接受 boot image，
  不能临时启动 vendor_boot；vendor_boot 设备首次测试必须写分区。
- 如果刷完无法进 recovery/系统，回 fastboot 刷回 stock：
  `fastboot flash vendor_boot_a ~/plf110/images/vendor_boot.img`。
- 如果解锁状态下仍被 vbmeta 拦（现象：刷回 stock 正常、刷 TWRP 直接回 bootloader 或红字）：
  再考虑 `fastboot --disable-verity --disable-verification flash vbmeta vbmeta.img`
  （只刷 vbmeta 分区，不要刷 vbmeta_system/vendor；此操作可能触发首次开机校验/清数据，先备份）。
  优先先确认 `fastboot getvar unlocked` 与 `ro.boot.verifiedbootstate=orange`。
- 数据备份：解锁/刷机过程可能触发清空，先确认重要数据已备份。

### 5.5 进 TWRP 后第一件事

```bash
adb devices -l
adb shell getprop ro.boot.slot_suffix
adb shell 'dmesg | tail -80' > dmesg_boot.txt
adb pull /tmp/recovery.log
```

## 6. 阶段六：常见启动失败排查顺序

按“卡第一屏（无 adb）→ 黑屏有 adb → 无 adb → 触摸 → 解密”顺序，每次只改一个变量。

### 6.1 卡第一屏 / 反复重启 / 直接回 bootloader（无 adb）

说明内核已启动但 TWRP init 之前/之中失败，或 bootloader 拒绝镜像。按顺序：

1. **镜像结构**：`vboot_v4.py info` 看 header v4、table 2 entries、fragment #0 大小未变、
   dtb_size 462472。`pack_vendor_boot.py --selftest` 必须 OK。
2. **AVB/解锁**：`fastboot getvar unlocked`，`fastboot getvar current-slot`。
   刷回 stock vendor_boot 验证设备能正常开机/进 stock recovery。若 stock 正常，问题在 recovery 分片。
3. **ramoops / pstore**：cmdline 给了 `ramoops.mem_address=0x48090000 ramoops.mem_size=0xe0000
   pmsg_size=0x80000 console_size=0x40000`。失败重启回 Android 后（需要 root）读取：

   ```bash
   adb shell su -c 'ls -l /sys/fs/pstore'
   adb shell su -c 'cat /sys/fs/pstore/console-ramoops-0' > console-ramoops.txt
   adb shell su -c 'cat /sys/fs/pstore/pmsg-ramoops-0' > pmsg-ramoops.txt
   adb shell su -c 'cat /proc/last_kmsg' > last_kmsg.txt
   ```

   重点 grep：`init:`、`Unable to load`、`SELinux`、`Kernel panic`、`modules`、`No such file`。
4. **init / 分片覆盖**：确认 TWRP recovery 分片内有 `init`、`system/bin/init`、`init.recovery.mt6989.rc`；
   platform 分片的 `first_stage_ramdisk/fstab.mt6989` 与 276 个模块完好。
   可用 `unpack_bootimg`/`vboot_v4.py unpack` 后再 `cpio -it` 检查。
5. **显示参数**：先关掉 `TW_SCREEN_BLANK_ON_BOOT`、临时把 `TW_BRIGHTNESS_PATH` 改到
   `/sys/class/leds/lcd-backlight/brightness`（已设）；确认 cmdline 的
   `oplus_bsp_tp_custom.dsi_display0` 没被覆盖（本方案不碰 DTB，正常不会）。
6. **TWRP 版本/分支**：确认 `twrp-16.0` 的 `platform_manifest` 与 Android 15/16 AIDL 库匹配。
   不要用 12.1 的 recovery 分片硬塞进 v4 表。
7. 有 UART 条件就接 MTK UART（8250_mtk，ttyS0），这是最快定位 init 早期失败的方法。

### 6.2 黑屏 / 花屏，但 adb 在线

```bash
adb shell 'dmesg | grep -iE "panel|dsi|drm|mipi|backlight|leds"' > dmesg_display.txt
adb shell 'ls -l /sys/class/leds/ /sys/class/backlight/ /dev/graphics/ /dev/dri/ 2>&1'
adb shell 'cat /sys/class/leds/lcd-backlight/brightness; cat /sys/class/graphics/fb0/modes 2>&1'
adb shell 'lsmod | grep -E "aa600|panel|mediatek-drm|mtk_disp|mali|ged"'
adb shell 'logcat -b all -d | grep -iE "minui|drm|fb|surface|display" | head -80'
```

处理：
- 若 `lsmod` 没有 `aa600_p_3_a0025_vdo_panel`：platform 模块未加载，检查
  `modules.load.recovery` 是否在分片里、`/lib/modules` 是否齐全。
- 若面板已 probe 但背光 0：`echo 2048 > /sys/class/leds/lcd-backlight/brightness` 试亮。
- 红蓝反：`BGRA_8888` ↔ `RGBX_8888`。
- 花屏/偏移：`TW_X_OFFSET/TW_Y_OFFSET/TW_W_OFFSET/TW_H_OFFSET` 或分辨率/帧率（先 60）。
- 黑屏但 `dmesg` 有 DSI timeout：检查 DTB/DTBO 是否仍是 stock 的（本方案是）。

### 6.3 无 adb / USB 不识别

```bash
adb devices -l
lsusb
# TWRP 内：
adb shell 'getprop sys.usb.config; getprop sys.usb.state; getprop sys.usb.controller; getprop sys.usb.configfs'
adb shell 'ls -l /config/usb_gadget/g1 /dev/usb-ffs/adb 2>&1'
adb shell 'cat /sys/class/udc/11201000.usb0/state 2>&1'
adb shell 'ps -A | grep -E "adbd|usb"'
adb shell 'dmesg | grep -i usb | tail -50'
```

处理：
- `sys.usb.controller` 必须是 `11201000.usb0`；设错为 `11211000.usb1` 或空则 gadget 不绑定。
- 检查 recovery 分片是否缺 `init.recovery.usb.rc`/adbd 相关文件；本树先用 TWRP 默认 USB init。
- `setprop sys.usb.config adb` 重试；再 `setprop sys.usb.config none; setprop sys.usb.config adb`。
- PC 换 USB 2.0 口/线；确认 udev 规则/adb server 正常。
- 若 `adbd` 反复退出，`logcat -b all -d | grep -i adbd` 看是否缺库。

### 6.4 触摸无反应

见 4.4。先确认 `getevent -pl` 是否有 `touchpanel`；没有则驱动/固件问题；有但 TWRP 不响应，
检查是否被 `TW_INPUT_BLACKLIST` 拉黑、event 节点权限、`/proc/bus/input/devices`。

### 6.5 解密失败 / 卡在 TWRP logo

见 4.2。优先看：
- `ps -A | grep -E "mcDriver|keymint|gatekeeper"` 是否都在；
- `getprop ro.vendor.trustonic.ready` 是否 true；
- `/dev/mobicore*` 权限与属主；
- `/tmp/recovery.log` 的 `Setup_Data_Partition` 段；
- `/metadata/vold/metadata_encryption` 是否存在 `encrypted_key`；
- `dmesg | grep -iE "dm-default-key|fscrypt|ice|ufs"`。

### 6.6 需要你贴给我的文件（如果仍起不来）

1. 刷机前后的 `fastboot getvar all`（至少 `unlocked/current-slot/partition-size:vendor_boot_a/partition-type:vendor_boot_a`）。
2. `python3 vboot_v4.py info vendor_boot_twrp.img` 与 `avbtool info_image` 的完整输出。
3. 失败后回 Android 读出的 `/sys/fs/pstore/console-ramoops-0`、`pmsg-ramoops-0`、`/proc/last_kmsg`。
4. 若 adb 在线：`dmesg`、`logcat -b all -d`、`/tmp/recovery.log`、`lsmod`、`getevent -pl`、
   `getprop` 全量。
5. 编译日志中失败目标的最后 100 行（`out/.../vendor_boot.img` / `recovery/root` 相关）。
6. 你的实际固件版本号（ColorOS 15/16/17、`ro.build.display.id`、`ro.bootimage.build.fingerprint`）。

## 7. 已验证 / 未验证

已验证（本机离线）：
- 从真实 `vendor_boot.img` 解析出 v4 头、2 个分片、DTB、AVB、偏移；
- `vboot_v4.py unpack` 解出 platform/recovery 分片并解压 lz4/cpio；
- `pack_vendor_boot.py --selftest`：重建逻辑内容逐字节一致，AVB digest 保持；
- 用真实分片再打包，输出 67,108,864 字节且 `vboot_v4.py info` 结构正确；
- 设备树中 TEE/KeyMint 二进制依赖闭包、模块列表、触控固件均已按真实 dump 落盘。

未验证（需要真机/源码树）：
- 未实际编译 TWRP（当前环境无 TWRP 源码树，且 135GB 空闲不足以舒适完成 Android 15/16 全量构建）；
- 未在真机刷入，因此显示/触控/ADB/解密是否一次成功需要按第 6 节实测迭代；
- `/data` 解密在“原厂 fstab 无 metadata_encryption=”这一点的兼容性，可能需要 TWRP crypto 小补丁；
- 短焦指纹、MTP、OTG、fastbootd 属于后续阶段，未启用/未验证。
