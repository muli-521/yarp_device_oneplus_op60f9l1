### 一加 Ace 5 竞速版（op60f9l1）YARP 构建仓库
=========================================

本仓库只放 **GitHub Actions 构建流程** 和原厂镜像（`vendor_boot.img.xz`、`vbmeta.img.xz`），设备树在独立仓库：

- 设备树：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
- 本仓库：`.github/workflows/build.yml` + `stock/vendor_boot.img.xz` + `stock/vbmeta.img.xz`

## 如何构建

1. 打开 **Actions** → `Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1)` → **Run workflow**
2. 等待约 40–100 分钟（会同步 TWRP-Test `twrp-16.0` 源码并克隆设备树）
3. 在运行页面底部下载 **Artifacts**：`yarp-op60f9l1-<sha>.zip`
4. 构建成功会自动创建 **Pre-release**（`yarp-pre-<run_number>`，在 Releases 页），可直接下载 `vendor_boot_yarp.img`
5. 解压 artifact 得到最终镜像 `vendor_boot_yarp.img`

## 刷入教程

准备：下载 Releases 里的 `vendor_boot_yarp.img`，以及原厂 `vbmeta.img`（仓库内自带，解压即可）：

```
xz -dc stock/vbmeta.img.xz > vbmeta.img
```

> 按键进不了 bootloader 时用命令进入：系统或 recovery 里 `adb reboot bootloader`；已在 fastbootd 里 `fastboot reboot bootloader`。

1. 重启至 bootloader / fastboot 模式：

   ```
   adb reboot bootloader
   ```

2. 去除 AVB 校验：

   ```
   fastboot --disable-verity --disable-verification flash vbmeta vbmeta.img
   ```

3. 刷入 YARP 镜像：

   ```
   fastboot flash vendor_boot vendor_boot_yarp.img
   ```

4. 重启：

   ```
   fastboot reboot
   ```

5. 验证（重启进入 Recovery）：

   ```
   adb reboot recovery
   ```

回退原厂：

```
xz -dc stock/vendor_boot.img.xz > vendor_boot_stock.img
fastboot flash vendor_boot vendor_boot_stock.img
```

（本机没有 `recovery` 分区，不要执行 `fastboot flash recovery`；不要刷 `boot`、`init_boot`、`dtbo`。）

## 注意事项

- 基线：PLF110 16.0.8.302（Android 16，内核 6.1.157），不要混用其它固件版本的 vendor_boot。
- `vendor_boot_yarp.img` 是最终镜像（`prebuilt/platform` 模块分片 + YARP recovery 分片 + 原厂 DTB + 用原厂参数重算的 AVB footer）。
- `vendor_boot_yarp_aosp.img` 是 AOSP 直出、未加 AVB footer 的版本，仅供排查，不建议刷。
- Pre-release 均为测试镜像，真机验证通过前不要当稳定版用。

## 手动编译

见设备树仓库 README：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
