### 一加 Ace 5 竞速版（op60f9l1）YARP 构建仓库
=========================================

本仓库只放 **GitHub Actions 构建流程** 和原厂 `vendor_boot.img.xz`，设备树在独立仓库：

- 设备树：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
- 本仓库：`.github/workflows/build.yml` + `stock/vendor_boot.img.xz`

## 如何构建

1. 打开 **Actions** → `Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1)` → **Run workflow**
2. 等待约 40–100 分钟（会同步 TWRP-Test `twrp-16.0` 源码并克隆设备树）
3. 在运行页面底部下载 **Artifacts**：`yarp-op60f9l1-<sha>.zip`
4. 构建成功会自动创建 **Pre-release**（`yarp-pre-<run_number>`，在 Releases 页），可直接下载 `vendor_boot_yarp.img`
5. 解压 artifact 得到最终镜像 `vendor_boot_yarp.img`

## 如何刷入

```
fastboot getvar current-slot
fastboot flash vendor_boot_a vendor_boot_yarp.img
fastboot reboot recovery
```

（当前槽是 b 就刷 `vendor_boot_b`；本机没有 `recovery` 分区。）

回退原厂：

```
xz -dc stock/vendor_boot.img.xz > vendor_boot_stock.img
fastboot flash vendor_boot_a vendor_boot_stock.img
```

## 注意事项

- 基线：PLF110 16.0.8.302（Android 16，内核 6.1.157），不要混用其它固件版本的 vendor_boot。
- `vendor_boot_yarp.img` 是最终镜像（`prebuilt/platform` 模块分片 + YARP recovery 分片 + 原厂 DTB + 用原厂参数重算的 AVB footer）。
- `vendor_boot_yarp_aosp.img` 是 AOSP 直出、未加 AVB footer 的版本，仅供排查，不建议刷。
- 不要刷 `boot`、`init_boot`、`dtbo`、`vbmeta`。

## 手动编译

见设备树仓库 README：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
