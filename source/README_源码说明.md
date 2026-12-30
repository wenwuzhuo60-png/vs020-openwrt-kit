# 源码改动说明（VS020 开源刷机包 v1.0）

最后更新：2026-12-30

本目录记录 VS020（EN7523/EN7562C + MT7916 + MT7530）OpenWrt 6.18.66 旧版固件相对上游源码的改动。旧版 v1.0 仅供历史回看；新版本请使用仓库 v2.0（OpenWrt 6.18.71 / rootfs v3）对应的源码说明。

## 1. `patches-local/`（同步到 `patches/`）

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

## 2. `modified-files/`

- `target/linux/airoha/dts/en7523-vs020.dts`：独立 `eeprom` 分区与 nvmem-cells，供 mt7915e 读取校准数据
- `target/linux/airoha/dts/en7523.dtsi`：NPU 预留内存节点补充 label
- `target/linux/airoha/en7523/config-6.18`：NET_DSA、mt7530、CMA 等配置
- `target/linux/airoha/image/Makefile`：加载地址调整为 `0x80088000`
- `target/linux/airoha/image/en7523.mk`：VS020 设备打包配置
- `package/base-files/Makefile`：去掉 REVISION 后缀，避免 apk 版本校验不一致

## 3. `new-files/`

- `package/base-files/files/lib/preinit/79_ubi_attach`：preinit 阶段 attach mtd5 UBI，挂载 rootfs_data overlay
- `package/system/fstools/patches/0001-ubi-rootfs_data-overlay.patch`：fstools 识别 UBI overlay
- `package/utils/cgi-io/Makefile`：cgi-io 包定义
- `target/linux/airoha/files/drivers/net/dsa/mt7530.h`：mt7530 EN7523 寄存器/头文件

## 4. 复现步骤（概述）

1. 准备 OpenWrt Snapshot 源码树（Linux 6.18.66，目标 `airoha/en7523`）。
2. 将 `patches-local/` 中的补丁应用到 `target/linux/airoha/patches-6.18/`。
3. 将 `modified-files/` 与 `new-files/` 按相对路径覆盖到源码树。
4. 使用对应的 `config-6.18` 编译内核与 rootfs，生成 `flash25.bin` 与 `flash25-fit.bin`。

构建产物：

- `flash25.bin`：9,437,440 B，MD5 `1d04a19dc5dd265bbc95550afebede4e`
- `flash25-fit.bin`：3,801,088 B，MD5 `50dd313df7b62a310ddbcfb346996465`

## 5. 许可

OpenWrt / Linux 内核改动基于 GPL-2.0 发布；刷机脚本基于 MIT 发布。