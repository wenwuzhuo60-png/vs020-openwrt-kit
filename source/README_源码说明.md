# 源码改动说明（VS020 开源刷机包）

本目录收齐了为让 VS020 正常工作所做的**全部自制内核/驱动/系统改动**（其余都是上游 OpenWrt 原样）。
完整构建树在WSL：`~/openwrt-src/openwrt`（OpenWrt Snapshot，Linux 6.18.66）。

## 1. `patches-local/` —— target/linux/airoha/patches-6.18/ 下的自制/新增内核补丁

| 补丁 | 解决的问题 |
|---|---|
| `930-43-...-net-dsa-mt7530-Add-EN7523-support.patch` | 给 DSA mt7530-mmio 驱动加 EN7523 交换机兼容项（MT7530 交换芯片可驱动） |
| `931-airoha-en7523-probe-order.patch` | airoha_eth 驱动按子节点 probe（eth-mac 顺序），EN7523 才能正确注册网口 |
| `934-arch-arm-en7523-text-offset.patch` | ARM `TEXT_OFFSET=0x88000`，与加载地址 0x80088000 对齐，否则内核跑偏 512KB 直接挂 |
| `950-airoe-en7523-support.patch` | airoha_eth 加 EN7523 soc_data（version=0x7523、1 个 PPE、xsi reset 数 0 等） |
| `962-airoha-en7523-rx-wholepage.patch` | RX 一个描述符用整页，修 page_pool 引用计数下溢（大流量/久跑后断网、pool 损坏） |
| `970-vs020-airoha-en7523-vs020-eth-fixes.patch` | EN7523 QDMA 把 RX DMA 地址截断到 64B 边界造成的 RX 帧错位（headroom 对齐到 64B 等） |
| `971-vs020-airoha-disable-tx-csum-offload.patch` | **关键**：EN7523 QDMA 带 DSA tag 的本地帧 TX 校验和/TSO 硬件卸载算错 → SSH/HTTP/DHCP 电脑侧全不通；EN7523 上关掉 `NETIF_F_IP_CSUM/IPv6_CSUM/TSO/TSO6` 交回软件算 |

> 另外被**禁用（移到 .disabled_* 目录）**的上游补丁：`930-46 en7523-introduce-pcs`、`930-47 pcs SGMII/PON serdes`、`930-48 restrict SGMII`、`930-49 USB/PCIe/XSI serdes`、`930-51 PON 1000Base-X`（EN7523 用不到 PCS，冲突，已删除；见 `changes.diff`）。

## 2. `modified-files/` —— 改过的既有文件（原样复制，diff 见 `changes.diff`）

| 文件 | 改了什么 |
|---|---|
| `target/linux/airoha/dts/en7523-vs020.dts` | 把 `reservearea` 改成独立的 `eeprom` 分区（0x6e0c000，带 `nvmem-cells`），MT7916 校准 EEPROM 正确读到（否则 WiFi 起不来） |
| `target/linux/airoha/dts/en7523.dtsi` | 给 NPU 预留内存节点加 label（供驱动引用 npu_binary/flag/pkt/phyaddr/rxdesc） |
| `target/linux/airoha/en7523/config-6.18` | 开 `NET_DSA`、`NET_DSA_MT7530_MMIO`、`NET_DSA_TAG_MTK`、CMA（32MB）等 |
| `target/linux/airoha/image/Makefile` | EN7523 内核 loadaddr 0x80200000 → **0x80088000** |
| `target/linux/airoha/image/en7523.mk` | VS020 设备打包列表（ubi/kmod-mt7915e/fitblk 等顺序整理） |
| `package/base-files/Makefile` | 去掉 base-files 版本号里的 REVISION 后缀，避免与 apk 版本校验不一致 |

## 3. `new-files/` —— 新增文件（原路径结构保留）

| 文件 | 作用 |
|---|---|
| `package/base-files/files/lib/preinit/79_ubi_attach` | preinit 阶段挂 tmpfs /dev、mknod ubi_ctrl、`ubiattach -m 5` 挂 rootfs_data 的 UBI 卷，让 overlay（UBIFS）能用、配置持久化 |
| `package/system/fstools/patches/0001-ubi-rootfs_data-overlay.patch` | fstools 优先用 ubi 驱动识破 rootfs_data（UBI 卷 overlay） |
| `package/utils/cgi-io/Makefile` | cgi-io 包 Makefile（配合 LuCI 上传/恢复用，GPLv2） |
| `target/linux/airoha/files/drivers/net/dsa/mt7530.h` | 随 mt7530 EN7523 支持引入的交换机头文件（MAT/寄存器定义等，30KB） |

## 4. 如何复现固件

1. 准备 OpenWrt 源码快照（含 `target/linux/airoha`，内核 6.18.66）；
2. 应用本目录：`patches-local/*` → `target/linux/airoha/patches-6.18/`；`modified-files/*`、`new-files/*` 按相同相对路径覆盖/放入构建树；删除上述 5 个 930-46..51 补丁；
3. `make -j8 target/linux/compile && make -j8 target/linux/install`（增量），产物在 `bin/targets/airoha/en7523/`：
   - `...-squashfs-sysupgrade.bin`（9437440B = `flash25.bin`）
   - `flash25-fit.bin` = `dd if=flash25.bin bs=1 count=3801088`（只要 FIT 部分）

## 5. 许可

上述改动基于 OpenWrt / Linux（GPL-2.0），以 GPL-2.0 发布。`changes.diff` 为相对构建树 git HEAD 的完整 diff（含被删的 5 个补丁）。