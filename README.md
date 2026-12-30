# VS020 开源固件刷机包 v1.0（OpenWrt 6.18.66，旧版归档）

更新日期：2026-12-30

适用设备：VS020 路由器（EN7562C/EN7523 SoC + MT7916 WiFi + MT7530 交换机，SPI-NAND 128MB，256MB RAM）

说明：本包为旧版 v1.0 归档，基于 Linux 6.18.66，仅供历史回看。新版本请使用仓库 v2.0 Release（OpenWrt 6.18.71 / rootfs v3）。

## 一、文件清单

| 文件 | 说明 |
|---|---|
| `flash25.bin` | 完整固件镜像（FIT 内核 + SquashFS 根文件系统，9,437,440 B）。新机首刷 / 救砖整刷用。MD5 `1d04a19dc5dd265bbc95550afebede4e` |
| `flash25-fit.bin` | 仅内核 FIT 镜像（3,801,088 B），用于已有 OpenWrt 的机器更新内核。MD5 `50dd313df7b62a310ddbcfb346996465` |
| `flash25_flash.py` | 串口 U-Boot + TFTP 整机刷写脚本 |
| `tftp_server.py` | TFTP 服务（UDP 69） |
| `一键刷机.bat` | Windows 下启动刷机脚本 |
| `patches/` | 内核补丁 970、971 |
| `source/` | 内核补丁、修改文件、新增文件和源码说明 |
| `sha256sums.txt` | 镜像 SHA256 校验值 |
| `问题与未解决记录.md` | 已解决项、已知限制与注意事项 |
| `LICENSE.txt` | 许可说明 |

本版包含的主要修复：

1. SPI-NAND / BMT 坏块管理支持。
2. EN7523 DSA + MT7530 交换机支持，3 个 LAN 口和 WAN 口可用。
3. mt7915e probe `-ENOMEM` 修复，Wi-Fi 可正常启动。
4. RX page_pool 分片归还引用计数下溢修复。
5. UBI rootfs_data overlay 持久化，重启配置不丢。
6. 关闭 EN7523 TX checksum/TSO 卸载，修复设备本体 SSH/HTTP/DHCP 大包不通。

## 二、刷机接线

- USB-TTL 串口模块：CH340（115200 8N1），TX/RX 交叉、共地、不接 VCC。
- 网线连接电脑网口与设备 LAN 口（不要接 WAN 口）。
- 电脑安装 Python 3 和 `pyserial`（`pip install pyserial`）。
- Windows 防火墙放行 Python 的 UDP 69 网络访问。

## 三、刷机方式

### 整机刷写 / 救砖（串口 U-Boot + TFTP）

1. 断电状态下接好串口和网线，确认系统识别到 CH340 串口。
2. 确认 `flash25.bin` 与 `flash25_flash.py` 位于同一目录。
3. 双击 `一键刷机.bat`，或运行 `python flash25_flash.py`，按提示给设备上电。
4. 脚本会校验 `flash25.bin` 的 MD5，通过 TFTP 写入 FIT 与 SquashFS，并清理 `rootfs_data`。
5. 刷写完成后按固件默认配置访问管理页面。

全程约 3～4 分钟，刷写期间不要断电。

### 仅更新内核（已有 OpenWrt 环境）

仅写 mtd3 kernel 分区，不修改 SquashFS 与配置：

```sh
wget http://<电脑IP>:8000/flash25-fit.bin -O /tmp/fit.bin
md5sum /tmp/fit.bin
# 应为 50dd313df7b62a310ddbcfb346996465
mtd -e kernel write /tmp/fit.bin kernel
md5sum /dev/mtd3ro
# 应同样为 50dd313df7b62a310ddbcfb346996465
```

写入完成后手动断电重启。不要使用 LuCI 刷写固件或 `sysupgrade`；该版本未适配标准 sysupgrade 流程。

## 四、常见问题

| 现象 | 处理 |
|---|---|
| 启动停在 U-Boot 提示符 | 通过串口进入 U-Boot 命令行后执行 `run bootcmd` 继续启动，或使用整机刷机重刷 |
| 串口打不开 | 在设备管理器中确认 CH340 对应的端口，并在脚本中调整串口端口 |
| TFTP 拉取失败 | 检查网线是否接在 LAN 口、防火墙是否放行 UDP 69、UDP 69 是否被占用 |
| 镜像 MD5 不一致 | 文件可能损坏，请重新拷贝并核对本页或 `sha256sums.txt` 的校验值 |
| 串口无输出 | 检查 TX/RX 是否交叉、GND 是否连接、CH340 是否正常识别 |

## 五、源码与许可

- 本包源码改动见 `source/`，复现方式见 `source/README_源码说明.md`。
- OpenWrt / Linux 内核改动采用 GPL-2.0；刷机脚本采用 MIT。
- 不重分发 U-Boot 与未授权原厂固件。
- 本版本为旧版归档，新用户请使用 v2.0 Release。