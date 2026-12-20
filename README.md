# 一加 Ace 5 竞速版（PLF110 / op60f9l1）— YARP Recovery

YARP（Yet Another Recovery Project）是 TWRP-Test 在 `twrp-16.0` 分支用 LVGL 新界面（gui2）做的第三方 Recovery。
本仓库是 **一加 Ace 5 竞速版（PLF110，代号 op60f9l1，天玑 9400e / MT6989）** 的设备树，用 GitHub Actions 自动构建。

## 仓库内容

| 路径 | 说明 |
|---|---|
| `device/oneplus/op60f9l1/` | 设备树（预编译 DTB、platform 模块、TEE/触控 blobs、打包工具） |
| `stock/vendor_boot.img.xz` | 原厂 Android 16（16.0.8.302）的 vendor_boot，构建时解压使用 |
| `.github/workflows/build.yml` | GitHub Actions 构建流程 |

## 如何构建

1. 打开仓库 **Actions** → 选 `Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1)` → **Run workflow**
2. 等待约 40–100 分钟（首次要同步 TWRP-Test 16.0 源码）
3. 在运行页面底部下载 **Artifacts**：`yarp-op60f9l1-<sha>.zip`
4. 解压得到要刷的镜像 `vendor_boot_yarp.img`

## 如何刷入

只刷当前槽，另一槽保留原厂用于回退：

```bash
fastboot getvar current-slot                        # 假设返回 a
fastboot flash vendor_boot_a vendor_boot_yarp.img   # 若为 b 则刷 vendor_boot_b
fastboot reboot recovery
```

回退到原厂：

```bash
xz -dc stock/vendor_boot.img.xz > vendor_boot_stock.img
fastboot flash vendor_boot_a vendor_boot_stock.img
```

## 注意事项

- 仅适用于 **PLF110 16.0.8.302（Android 16，内核 6.1.157）**。手机是其它版本时，需要先按对应固件重新提取 prebuilts 再构建。
- 本机**没有 recovery 分区**，不要执行 `fastboot flash recovery`。
- 不要刷 `boot`、`init_boot`、`dtbo`、`vbmeta`。
- 产物说明：
  - `vendor_boot_yarp.img`：**最终镜像**（原厂 platform 分片 + YARP recovery 分片 + 原厂 DTB + 重新生成 AVB footer）
  - `vendor_boot_yarp_aosp.img`：AOSP `vendorbootimage` 原始产物，仅供排查，不建议直接刷

## 构建失败怎么办

| 现象 | 处理 |
|---|---|
| 构建报错 | 看 Actions 日志最后 100 行，把 `error:` 附近内容发出来 |
| 刷后黑屏 / 触摸失效 | 检查原厂 `vendor_boot` 与手机当前 `boot.img` 内核版本是否一致（应为 `6.1.157-android14-11-o-g30aad7550341`） |
| adb 在线但卡在 YARP logo | 抓 `/tmp/recovery.log`、`dmesg`、`logcat -b all -d` 再排查 |
| 磁盘不足（No space left） | 换更大磁盘的 self-hosted runner 或精简同步的源码项目 |
