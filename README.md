# OnePlus Ace 5 Racing (PLF110 / op60f9l1) — YARP (TWRP-Test 16.0) GitHub Actions 构建

YARP = **Yet Another Recovery Project**：TWRP-Test 组织在 `twrp-16.0` 分支上把 TWRP 的界面换成
LVGL `gui2` 的恢复。它沿用 TWRP 的构建系统，所以目录名、lunch 目标、`TW_*` 变量仍叫 `twrp`。
只要使用 `TWRP-Test/platform_manifest_twrp_aosp` 的 `twrp-16.0` 分支 HEAD，编译出来的就是 YARP
（`bootable/recovery` HEAD 带 `gui2`；经典 TWRP 则停留在 GUI2 之前的提交 `0315dbb5`）。

本仓库参考了 `xiaomi-mt6991-twrp/twrp_device_xiaomi_dash` 的设备树与 GitHub Actions 构建流程。

## 仓库内容

- `device/oneplus/op60f9l1/`：设备树（Android 16 / ColorOS 16 基线，kernel 6.1.157）
- `stock/vendor_boot.img.xz`：同版本原厂 vendor_boot 的 xz 压缩（workflow 会解压成 `stock/vendor_boot.img`，64 MiB；用于替换 type-2 recovery 分片并重建 AVB footer）
- `.github/workflows/build.yml`：GitHub Actions 一键编译 YARP 的 workflow

## 前置要求

1. 手机当前系统必须是 **PLF110_16.0.8.302(CN01)**（Android 16，内核 6.1.157）。
   如果手机是其它 Android 16 小版本或 ColorOS 15，需要把对应版本的 `vendor_boot.img` 和
   `vendor.img`/`odm.img` 解出的文件重新跑
   `device/oneplus/op60f9l1/tools/extract_prebuilts.py`，否则渲染/触摸/解密会失败。

2. GitHub 账号。**public 仓库** 的 Actions 免费；private 仓库按分钟计费。
   原厂 `vendor_boot.img` 为 64 MiB，仓库里以 26 MiB 的 `.xz` 形式保存。

## 构建

推送后，打开仓库页面 → **Actions** → `Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1)`
→ **Run workflow**。

等待约 40–100 分钟。workflow 会先清理 runner 自带 SDK，再完整浅克隆 TWRP-Test `twrp-16.0`（约 30GB），
同步后删除 `.repo` 的 git 对象库释放空间。构建结束后在运行页面底部 **Artifacts** 下载
`yarp-op60f9l1-<sha>.zip`：

- `vendor_boot_yarp.img`：最终刷入镜像（YARP recovery 分片 + 原厂 platform 分片 + 原厂 DTB + 重建 AVB footer）
- `vendor_boot_yarp_aosp.img`：AOSP `m vendorbootimage` 的原始产物（排查用）
- `verify.txt`、`pack.log`：结构与 AVB 校验输出
- 失败时附带 `twrp/out/error.log`

## 刷入（只刷当前槽，保留另一槽原厂作回退）

```bash
fastboot getvar current-slot                 # 例如 a
fastboot getvar partition-size:vendor_boot_a # 必须为 0x4000000
fastboot flash vendor_boot_a vendor_boot_yarp.img
fastboot reboot recovery                     # 不行再按 Power + Vol Down
```

回退：

```bash
xz -dc stock/vendor_boot.img.xz > stock/vendor_boot.img
fastboot flash vendor_boot_a stock/vendor_boot.img
```

**不要**执行 `fastboot flash recovery`（本机没有 recovery 分区），也不要先刷 `boot`、`init_boot`、`dtbo`、`vbmeta`。

## 参考 dash 的设备树对齐项

- `runs-on: ubuntu-24.04`
- `repo init --depth=1 ... -b twrp-16.0`，`repo sync -c -j$(nproc) --no-tags --no-clone-bundle`
- `lunch twrp_op60f9l1-bp2a-eng` → `m vendorbootimage`
- BoardConfig 补充了 dash 使用的 YARP 相关项：`TW_INCLUDE_OMAPI`、`TW_INCLUDE_NTFS_3G`、
  `TW_INCLUDE_LOGCAT` / `TARGET_USES_LOGD`、`TW_ENABLE_ALL_PARTITION_TOOLS`、
  `TW_RECOVERY_ADDITIONAL_RELINK_LIBRARY_FILES`（`libfs_mgr_binder.so`、`libsnapshot.so`）
- 与 dash 不同，本机原厂 `vendor_boot.img` 里的 platform 分片（276 个模块 + `fstab.mt6989`）
  和 DTB 是 OTA 配套的，所以 workflow 在 `m vendorbootimage` 之后调用设备树里的
  `tools/pack_vendor_boot.py`，只替换 type-2 recovery 分片并重建原厂 unsigned hash footer。

## 如果 workflow 失败

- **磁盘不足（`No space left on device`）**：换成更大磁盘的 self-hosted runner。
- **Soong 报 `unrecognized module type` / 缺项目**：通常是同步不完整，重跑 workflow；仍失败检查 `Sync` 日志里是否有 502/超时项。
- **编译错误**：看 Actions 日志最后 100 行，重点找 `error:` 所在目标（常是某个 `PRODUCT_PACKAGES` 依赖没被 include，或 `device.mk` 需要补包）。
- **刷入后黑屏/触摸失效**：确认 `stock/vendor_boot.img` 的 kernel 版本和手机当前 boot.img 一致（应为 `6.1.157-android14-11-o-g30aad7550341`）。
- **adb 在线但卡在 YARP logo**：抓 `/tmp/recovery.log`、`dmesg`、`logcat -b all -d` 排查显示/触控与 TEE 服务。
- **想构建经典 TWRP 而不是 YARP**：在 `Sync` 步骤后把 `bootable/recovery` 检出到 GUI2 之前的提交 `0315dbb5` 再编译。
