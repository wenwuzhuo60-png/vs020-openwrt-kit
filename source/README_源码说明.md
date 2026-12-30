# VS020 源码改动说明

最后更新：2026-12-29

本目录记录 VS020（EN7523/EN7562C + MT7916 + MT7530）OpenWrt 6.18.71 移植版本相对上游源码的改动。构建基线为 OpenWrt Snapshot（Linux 6.18.71，目标 `airoha/en7523`）。完整构建树不随本包分发，可按以下目录说明在本地 OpenWrt 构建环境中复现。

## 1. 内核补丁：`patches/`（与 `patches-local/` 同步）

目标路径：`target/linux/airoha/patches-6.18/`

| 补丁 | 作用 |
|---|---|
| 930-43 | DSA mt7530-mmio 增加 EN7523 支持 |
| 931 | airoha_eth 按子节点 probe，正确注册网口 |
| 934 | ARM `TEXT_OFFSET=0x88000`，对齐加载地址 `0x80088000` |
| 950 | airoha_eth 增加 EN7523 soc_data |
| 962 | RX 一描述符整页，修复 page_pool 引用计数下溢 |
| 970 | EN7523 QDMA RX DMA 64B 对齐、headroom 68 等修复 |
| 971 | EN7523 关闭 TX checksum/TSO offload |
| 972 | EN7523 PPE 硬件 NAT / flow offload |
| 975 | MediaTek PCIe 根端口 quirk |
| 976 | EN7523 NPU WiFi pkt pool |
| 977 | NPU offload SoC 字段 |
| 978 | NPU WLAN chip enum |
| 979 | QDMA0 ring6 irq1 预留 NPU |
| 980 | WED v1 移植（airoha_wed + mtk_wed 公共层）与 wired-only PPE 策略 |
| 981 | WiFi fastpath 多缓冲（1024+470）RX 拼包直发无线分支 |

980 的基线：Linux 6.18.66 + `generic/backport-6.18` + `generic/pending-6.18` + `generic/hack-6.18` + `airoha/patches-6.18` 930–979；981 叠加在 980 之上。

## 2. `modified-files/`

- `target/linux/airoha/dts/en7523-vs020.dts`、`en7523.dtsi`：VS020 设备树（NPU/WED 节点、EEPROM 分区等）
- `target/linux/airoha/en7523/config-6.18`：DSA、PPE、WED、NPU、CMA、内存配置
- `target/linux/airoha/image/Makefile`、`en7523.mk`：加载地址与镜像打包
- `package/base-files/Makefile`：去掉 REVISION 后缀
- `package/kernel/mt76/Makefile`：指向本地 mt76 源码目录（复现时改为解压后的 mt76 路径）

## 3. `new-files/`

- `package/base-files/files/lib/preinit/79_ubi_attach`：开机 attach mtd5/mtd11 UBI；首次启动若 mtd11 为空片则自动格式化并创建 `overlay_extra` 卷，已有 UBI 保持不变
- `package/system/fstools/patches/0001-ubi-rootfs_data-overlay.patch`：fstools 识别 UBI overlay
- `package/utils/cgi-io/Makefile`：cgi-io 包定义
- `target/linux/airoha/files/drivers/net/dsa/mt7530.h`：mt7530 EN7523 寄存器/头文件

## 4. `mt76/`

`mt76-vs020-wed-npu-src.tar.gz` 为适配 WED/NPU 的 mt76 源码快照（上游基线提交 `b9d8ff7317348f9ea4b1e205f7f77fa1b4351999`），包含：

- MT7916 legacy NPU RX support for EN7523
- mt7915: adapt WED PPE check to 5-arg kernel API
- mt7915: allow EN7523 scratch hostadpt ring pointers during NPU init
- NPU RX 调试计数/采样与初始化失败步骤

## 5. 复现步骤（概述）

1. 准备 OpenWrt Snapshot 源码树（Linux 6.18 系列，选择 `airoha/en7523` 目标）。
2. 将 `patches/` 中的内核补丁应用到 `target/linux/airoha/patches-6.18/`。
3. 将 `modified-files/` 与 `new-files/` 按相对路径覆盖到源码树。
4. 解压 `mt76/mt76-vs020-wed-npu-src.tar.gz`，修改 `package/kernel/mt76/Makefile` 指向该源码目录。
5. 使用 `config-6.18` 编译内核 FIT 与 rootfs；按需打包 `flash25.bin`。

已构建产物：

- `flash25-fit-wed-6.18.71-fastpath-multi.bin`：3,801,088 B，MD5 `62329e36d84b83f204a4b7cb4f44e386`
- `rootfs_v3/flash26-rootfs-v3.bin`：13,500,416 B，MD5 `983e466e097349623bf565e1ad9de278`
- `rootfs_v3/flash26-rootfs-v3-raw.squashfs`：5,427,534 B，MD5 `d6431f63483c4a5462f342084b7441b9`

## 6. 许可

OpenWrt / Linux 内核改动基于 GPL-2.0 发布；本包脚本基于 MIT 发布。