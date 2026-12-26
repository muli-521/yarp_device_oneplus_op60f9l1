### 一加 Ace 5 竞速版（op60f9l1）YARP 构建仓库
=========================================

本仓库只放 **GitHub Actions 构建流程** 和原厂镜像（`vendor_boot.img.xz`、`vbmeta.img.xz`），设备树在独立仓库：

- 设备树：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
- 本仓库：`.github/workflows/build.yml` + `stock/vendor_boot.img.xz` + `stock/vbmeta.img.xz`

## 功能

- [✓] Fastbootd（FBD）：正常
- [✓] 显示（1080×2392，亮度可调）：正常
- [✓] ADB / ADB sideload：正常
- [✓] 触摸（Synaptics S3910 / FocalTech FT3683G）：正常
- [✓] /data 解密（Trustonic KeyMint 3 + FBE + metadata 加密）：正常
- [✓] 震动（点击震动反馈）：正常
- [✓] MTP：正常
- [ ] USB-OTG：无设备测试

> 状态：**正在适配所有版本中**，各内核版本的镜像会随每次构建发布到该次构建的 Pre-release 中（tag 带时间戳）。

## 如何构建

1. 打开 **Actions** → `Build YARP for OnePlus Ace 5 Racing (PLF110 / op60f9l1)` → **Run workflow**
2. 等待约 40–100 分钟（会同步 TWRP-Test `twrp-16.0` 源码、编译一次 YARP，再按内核版本分别打包）
3. 在运行页面底部下载 **Artifacts**：`yarp-op60f9l1-<sha>.zip`，内含每个内核版本一个目录（目录名即内核版本，如 `6.1.157`），目录里三个文件（不压缩）
   - `vendor_boot_yarp.img`：该内核版本的最终镜像
   - `vendor_boot_yarp_aosp.img`：同内容、无 AVB footer，仅供排查
   - `all_img.sha256`：上面两个镜像的 sha256
4. 构建成功会自动创建一个新的 **Pre-release**（Releases 页，tag 带构建时间戳，每次构建一个），所有内核版本的镜像都在同一个 Pre-release 里，文件名带内核版本号（如 `vendor_boot_yarp_6.1.157.img`）

## 内核对应关系

| 内核版本 | 对应固件 | 镜像文件（在 Pre-release 里） |
|---|---|---|
| 6.1.157 | PLF110 16.0.8.302（Android 16 / ColorOS 16） | `vendor_boot_yarp_6.1.157.img` |
| 6.1.115 | PLF110 15.0.2.104（Android 15 / ColorOS 15） | `vendor_boot_yarp_6.1.115.img` |

两个镜像的基础内容相同（设备树 prebuilt platform + YARP recovery 分片 + prebuilt DTB），
仅 AVB footer 的 salt/fingerprint 按各自固件原厂 vendor_boot 生成；按手机当前内核版本取对应文件即可。
新增固件版本时，把该版本原厂 `vendor_boot.img` 压缩成 `stock/vendor_boot-<固件版本>.img.xz` 放进本仓库，
并在 `.github/workflows/build.yml` 的 `VERSIONS` 列表里加一行 `<固件版本>|<内核版本>|vendor_boot-<固件版本>.img.xz`，CI 会自动多产出一份镜像。

## 刷入教程

```
1. 重启至 bootloader/fastboot 模式
   adb reboot bootloader

2. 去除 avb
   fastboot --disable-verity --disable-verification flash vbmeta vbmeta.img

3. 刷入 yarp 镜像
   fastboot flash vendor_boot vendor_boot_yarp.img

4. 重启并进入 recovery
   fastboot reboot recovery
```

（本机没有 `recovery` 分区，不要执行 `fastboot flash recovery`；不要刷 `boot`、`init_boot`、`dtbo`。）

> 以上操作建议使用 platform-tools（`adb` / `fastboot`）。

## 注意事项

- 基线：PLF110 16.0.8.302（Android 16，内核 6.1.157），不要混用其它固件版本的 vendor_boot。
- `vendor_boot_yarp.img` 是最终镜像（`prebuilt/platform` 模块分片 + YARP recovery 分片 + 原厂 DTB + 用原厂参数重算的 AVB footer）。
- `vendor_boot_yarp_aosp.img` 是 AOSP 直出、未加 AVB footer 的版本，仅供排查，不建议刷。
- Pre-release 均为测试镜像，真机验证通过前不要当稳定版用。

## 手动编译

见设备树仓库 README：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
