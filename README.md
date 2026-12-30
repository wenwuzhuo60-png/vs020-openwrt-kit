# VS020 开源刷机包（6.18.71 / rootfs v3，装插件之前版本）

更新日期：2026-12-29

适用设备：VS020 路由器（EN7562C/EN7523 SoC + MT7916 WiFi + MT7530 交换机，SPI-NAND 128MB，256MB RAM）

本包是**装插件之前的版本**：Linux 6.18.71 + WED v1 + PPE 有线硬件 offload + EN7523 WiFi fastpath 多缓冲 + rootfs v3，**不含** Argon 主题、Xray 透明代理、流量统计等后加插件。

## 文件清单

| 路径 | 说明 |
|---|---|
| `flash25.bin` | 整机刷机镜像（FIT + rootfs v3 裸 SquashFS），9,437,184 B，MD5 `f7324fe0c4ec8f356c34c357724750cb`，SHA256 `cbf615f63cd1ed52f2056c1c5a3959e872dc28b70a371e875a675876e1166b6c`；配合 `flash25_flash.py` 串口 U-Boot + TFTP 整机刷写/救砖 |
| `flash25-fit-wed-6.18.71-fastpath-multi.bin` | 6.18.71 + WED v1 + PPE + WiFi fastpath 多缓冲内核 FIT，3,801,088 B，MD5 `62329e36d84b83f204a4b7cb4f44e386`，SHA256 `214feb0e31304d0a826104e6e5264484f49a00e608f7b26cf716cc40cceb7376` |
| `rootfs_v3/` | rootfs v3：`flash26-rootfs-v3.bin`（13,500,416 B，MD5 `983e466e097349623bf565e1ad9de278`）、`flash26-rootfs-v3-raw.squashfs`（5,427,534 B，MD5 `d6431f63483c4a5462f342084b7441b9`）、`build_rootfs_v3_6.18.71.sh` |
| `flash25_flash.py`、`tftp_server.py`、`uboot_flash_kernel.py`、`一键刷机.bat` | 串口 U-Boot + TFTP 整机刷写/救砖脚本；`flash25_flash.py` 的 MD5 对应本包 `flash25.bin` |
| `patches/` | 当前 6.18 内核补丁 930、931、934、950、962、970、971、972、975–981（980 = WED v1 wired-only；981 = WiFi fastpath 多缓冲） |
| `source/patches-local/` | 与 `patches/` 同步的内核补丁 |
| `source/modified-files/`、`source/new-files/` | DTS、`config-6.18`、preinit `79_ubi_attach`、mt76 Makefile 等改动文件 |
| `source/mt76/mt76-vs020-wed-npu-src.tar.gz` | WED/NPU 适配后的 mt76 源码快照 |
| `source/README_源码说明.md`、`source/changes.diff`、`source/fastpath-reference/` | 源码说明、改动汇总与 fastpath 参考文件 |
| `问题与未解决记录.md` | 踩坑与已知限制 |
| `LICENSE.txt` | GPL-2.0 / MIT 许可说明 |
| `sha256sums.txt` | 文件校验值 |

## 版本内容

1. SPI-NAND/BMT 坏块管理、EN7523 DSA + MT7530 三口 LAN + WAN。
2. mt7915e probe `-ENOMEM`、MT7916 EEPROM 校准分区修复；QDMA RX 整页/64B 对齐/headroom 68。
3. TX checksum/TSO 卸载关闭，修复设备本体 SSH/HTTP/DHCP 大包不通。
4. UBI `rootfs_data` overlay 持久化；外扩 mtd11 UBI 卷 `overlay_extra`（extroot，约 35.7 MB 总 / 33.2 MB 可用）。
5. PCIe quirk、NPU/QDMA 预留内存回收、CMA 16MB。
6. EN7523 PPE 硬件 NAT / flow offload（972）；WED v1 移植（980）。
7. WED + PPE 共存：有线流走 PPE 硬件 offload，WiFi 流保留 WED + 软件 flowtable，避免插 WAN 卡死。
8. rootfs v3 内置 NPU 固件，修复 extroot 挂载时序导致首次启动 WiFi 不自动起；首次启动检测到 mtd11 为空片时自动 `ubiformat` 并创建 `overlay_extra` 卷，已有 UBI 则不动；自动创建 `/dev/ubi1_0` 别名兼容 fstab。
9. Linux 6.18.71 + WiFi fastpath 多缓冲（981）：修复 5G 下载卡死；默认 `en7523_wifi_fastpath=1` 静默开启，5G 下载实测 700+ Mbps。

## 刷写方式

### 整机刷写 / 救砖（串口 U-Boot + TFTP）

1. 接好 CH340 等 USB-TTL 串口（115200 8N1，端口按系统实际识别选择）和网线到 LAN 口。
2. 放行 Windows 防火墙 UDP 69。
3. 双击 `一键刷机.bat`，或运行 `python flash25_flash.py`，按提示给设备上电。
4. 脚本会校验 `flash25.bin` 的 MD5，进入 U-Boot 后 TFTP 拉取并写入 FIT（`0xC0000`，`0x3A0000`）与 rootfs（`0xCE0000`，`0x560000`），并清 `rootfs_data`。
5. 首次启动时 rootfs 内的 `79_ubi_attach` 会自动检测 mtd11：若为空片则自动格式化并创建 `overlay_extra` 卷（约 35.7MB extroot），用户无需手动执行 `ubiformat`；若 mtd11 已有 UBI 则保持不动。

### 只刷内核（mtd3）

```sh
mtd -e kernel write /tmp/flash25-fit-wed-6.18.71-fastpath-multi.bin kernel
sync
md5sum /dev/mtd3ro
# 应为 62329e36d84b83f204a4b7cb4f44e386
```

### 只刷 rootfs（mtd4）

```sh
mtd -e rootfs write /tmp/flash26-rootfs-v3.bin rootfs
sync
md5sum /dev/mtd4ro
# 应同 rootfs_v3/flash26-rootfs-v3.bin 的 MD5
```

刷完由人工断电上电，不要远程 `reboot`；不要动 `bootloader`、`romfile`、`eeprom`、`scdata`、`extra` 等分区。本版本没有 sysupgrade 在线升级适配，升级用 `mtd` 或串口整机刷写。

## 回退与注意

- 刷机前请自行完整备份分区与配置；备份可能包含 Wi-Fi 密码、SSH 密钥、MAC 地址和射频校准数据，请加密保存，不要上传至公开位置。
- 只写内核时不动 rootfs/overlay；只写 rootfs 时不动内核/overlay。
- 5G 使用 36/160MHz，重启后需等约 60 秒 CAC 才出现 SSID。
- 开源/内核改动遵循 GPL-2.0；脚本 MIT；不重分发 U-Boot 与未授权原厂固件。