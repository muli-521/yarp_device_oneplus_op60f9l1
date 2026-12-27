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
4. 构建成功会自动创建一个新的 **Pre-release**（Releases 页，tag 带构建时间戳，每次构建一个），每个内核版本一个镜像，文件名带内核版本号（如 `vendor_boot_yarp_6.1.157.img`）

## 内核对应关系

| 内核版本 | 参考固件 | 镜像文件（在 Pre-release 里） |
|---|---|---|
| 6.1.157 | PLF110 16.0.8.302（ColorOS 16 系）/ 17.0.0.101（ColorOS 17 系） | `vendor_boot_yarp_6.1.157.img` |
| 6.1.115 | PLF110 15.0.2.104（Android 15 / ColorOS 15 系） | `vendor_boot_yarp_6.1.115.img` |

- 每个内核版本只出一个镜像：设备树 prebuilt platform + YARP recovery 分片 + prebuilt DTB，
  仅 AVB footer 的 salt/fingerprint 按对应固件原厂 vendor_boot 重算（mode=aosp）。
- 解密的版本信息（`ro.build.version.release` / `ro.build.version.security_patch` /
  `ro.vendor.build.security_patch`）在 recovery 运行时从当前系统的 build.prop 动态读取并覆盖，
  因此不再针对单个 Android / ColorOS 版本单独适配或出包。
- **6.1.157 同时适配 ColorOS 16 与 ColorOS 17**：两者内核同为 6.1.157（仅内核 commit 后缀不同，
  c16 `g30aad7550341` / c17 `ga05da223fb30`），解密版本信息运行时动态读取、AVB 校验刷入前已用
  `vbmeta` 关闭，因此 6.1.157 镜像在 c16（16.0.8.302）与 c17（17.0.0.101）上通用。镜像以 c16 的
  prebuilt 模块打包，若在 c17 上遇到模块加载失败（vermagic commit 不匹配），再考虑为 c17 单独出包（mode=cross）。
- 新增内核版本时，把该版本原厂 `vendor_boot.img` 压缩成 `stock/vendor_boot-<固件版本>.img.xz` 放进本仓库，
  并在 `.github/workflows/build.yml` 的两处 `VERSIONS` 列表里各加一行 `<固件版本>|<内核版本>`（打包处三列），CI 会多产出一份该内核的镜像。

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

- **按手机当前内核版本（`uname -r`）选择对应镜像**，例如内核 6.1.157 选 `vendor_boot_yarp_6.1.157.img`。
- **每次刷 vendor_boot 前都必须先刷 `vbmeta`（第 2 步，带 `--disable-verity --disable-verification`）**；OTA 后或只刷 vendor_boot 不刷 vbmeta，AVB 校验不通过会导致系统无限重启/开机失败。
- `vendor_boot_yarp.img` 是最终镜像（platform 模块分片 + YARP recovery 分片 + DTB + 用对应固件原厂参数重算的 AVB footer）。
- `vendor_boot_yarp_aosp.img` 是未加 AVB footer 的版本，仅供排查，不建议刷。
- Pre-release 均为测试镜像，真机验证通过前不要当稳定版用。

## 手动编译

见设备树仓库 README：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
