### 一加 Ace 5 竞速版（op60f9l1）YARP
=====================================

一加 Ace 5 竞速版（型号 PLF110，代号 `op60f9l1`，天玑 9400e / MT6989）的 YARP（TWRP-Test `twrp-16.0` + LVGL GUI2）Recovery。

- 本仓库：GitHub Actions 构建流程（`.github/workflows/build.yml`）与原厂镜像（`stock/vendor_boot-*.img.xz`）
- 设备树：<https://github.com/muli-521/android_device_oneplus_op60f9l1>
- 产物：按「内核版本 + 对应 ColorOS 版本」分包的 `vendor_boot` 镜像，每次构建发布到该次构建的 Pre-release（tag 带时间戳），不覆盖旧版。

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

## 内核对应关系

每次构建产出 5 份镜像，文件名规则：`vendor_boot_yarp_<内核版本>_<系统版本>.img`

| 内核版本 | 参考原厂固件 | 镜像文件（在 Pre-release 里） |
|---|---|---|
| 6.1.157 | 16.0.8.302（ColorOS 16 系） | `vendor_boot_yarp_6.1.157_c16.img` |
| 6.1.157 | 17.0.0.101（ColorOS 17 系） | `vendor_boot_yarp_6.1.157_c17.img` |
| 6.1.134 | 16.0.0.203（ColorOS 16 系） | `vendor_boot_yarp_6.1.134_c16.img` |
| 6.1.172 | 17.0.1.200（ColorOS 17 系） | `vendor_boot_yarp_6.1.172_c17.img` |
| 6.1.115 | 15.0.2.104（ColorOS 15 系） | `vendor_boot_yarp_6.1.115_c15.img` |

- 全部为 `mode=cross`：platform 分片取对应原厂 vendor_boot 的「内核模块 + module 列表 + first-stage fstab」，recovery 分片为 YARP，DTB 与 AVB footer 的 salt/fingerprint 按对应固件原厂 vendor_boot 重算。
- 解密所需的版本信息（Android release / 安全补丁日期）在 recovery 运行时从当前系统动态读取，不单独按 Android 版本出包。
- 新增固件/内核：把该固件原厂 `vendor_boot.img` 压成 `stock/vendor_boot-<固件版本>.img.xz` 放进本仓库，并在 `.github/workflows/build.yml` 的两处 `VERSIONS` 列表各加一行（CI 会多产出一份对应镜像）。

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

- **按手机当前内核版本（`uname -r`）与系统版本选择对应镜像**，例如内核 6.1.172 + ColorOS 17.0.1.200 选 `vendor_boot_yarp_6.1.172_c17.img`。
- **每次刷 vendor_boot 前都必须先刷 `vbmeta`（第 2 步，带 `--disable-verity --disable-verification`）**；OTA 后或只刷 vendor_boot 不刷 vbmeta，AVB 校验不通过会导致系统无限重启/开机失败。
- 每份镜像都是最终镜像（platform 模块分片 + YARP recovery 分片 + DTB + 按对应固件原厂参数重算的 AVB footer），不再提供无 AVB footer 的 `_aosp` 版本。
- 支持在 YARP 内直接安装官方全量包（`payload.bin` 的 A/B OTA zip）：勾选「校验刷机包签名」也能通过（recovery 已内置 ColorOS 的 OTA 证书 `local_OTA.x509.pem`）。
- 默认不开启 MTP（需要时在 Mount 页面手动打开；若旧设置文件里保存过开启状态，手动关一次即可）。
- 格式化 Data 可直接执行（已停用会占用 `odm_a` 映射的 stock 震动 HAL）。
- Pre-release 均为测试镜像，真机验证通过前不要当稳定版用。
