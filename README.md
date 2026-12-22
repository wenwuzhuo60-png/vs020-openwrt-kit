# VS020 开源固件刷机包（OpenWrt 6.18.66 定制版）

生成日期：2026-12-22
适用设备：VS020 路由器（Sercomm 代工，EN7562C/EN7523 SoC + MT7916 WiFi（2.4G+5G）+ MT7530 交换机，SPI-NAND 128MB，256MB RAM）
固件基础：开源 OpenWrt（Snapshot，Linux 6.18.66，squashfs + UBI overlay）

---

## 一、包里有什么

| 文件 | 说明 |
|---|---|
| `flash25.bin` | **完整固件**（FIT 新内核 + squashfs 根文件系统，9437440 字节）。新机首刷 / 救砖整刷用。MD5 `1d04a19dc5dd265bbc95550afebede4e` |
| `flash25-fit.bin` | **仅内核 FIT 镜像**（3801088 字节）。给已经是 OpenWrt 的机器升级/换内核用，只写 kernel 分区，不动配置。MD5 `50dd313df7b62a310ddbcfb346996465` |
| `flash25_flash.py` | 新机一键刷机脚本（自动：找 CH340 串口 → 进 U-Boot `ECNT>` → TFTP 拉镜像 → 擦写 FIT + squashfs + 清 rootfs_data → cmp.b 校验 → reset） |
| `tftp_server.py` | 脚本内置的 TFTP 服务（UDP 69，支持 blksize/tsize OACK） |
| `一键刷机.bat` | 双击启动上面那个脚本 |
| `patches/970-vs020-airoha-en7523-vs020-eth-fixes.patch` | 自制内核补丁①：EN7523/VS020 以太网/DSA 修复合集 |
| `patches/971-vs020-airoha-disable-tx-csum-offload.patch` | 自制内核补丁②：**关闭 EN7523 QDMA TX 硬件校验和/TSO 卸载**（修 LAN 口 SSH/网页/DHCP 不通的根因） |
| `source/` | **全套开源源码改动**：`patches-local/`（7 个自制 airoha 补丁）、`modified-files/`、`new-files/`、`changes.diff`、`README_源码说明.md` |
| `sha256sums.txt` | 两个镜像的 SHA256 校验文件 |
| `问题与未解决记录.md` | 已解决/未攻下/踩过的坑 + 合规许可说明（必看） |
| `LICENSE.txt` | 许可说明 |

**这套固件比原版多了什么修复**（自下而上）：
1. SNAND/airoha BMT 支持（坏块表，NAND 可用）
2. EN7523 的 DSA+MT7530 交换机支持、链路/端口修复（三个 LAN 口 + WAN 口正常）
3. mt7915e 驱动 probe `-ENOMEM` 修复（WiFi 能起）
4. RX page_pool 分片归还引用计数下溢修复（长时间跑不掉线）
5. UBI 持久化（rootfs_data 作为 UBI 卷，overlay 可写、配置重启不丢）
6. **TX 校验和卸载修复（本镜像关键）**：EN7523 QDMA 带 DSA tag 的本地帧 TX csum 算错，导致电脑侧 SSH 22 / HTTP 80 / DHCP 全部“能到路由器但回不来”；修法是把 `NETIF_F_IP_CSUM/IPv6_CSUM/TSO/TSO6` 从 eth 特性里清掉，交回内核软件算。

---

## 二、接线（刷机需要 USB-TTL 串口）

- 串口模块：CH340（VID_1A86 / PID_7523），参数 **115200 8N1**
- 板子端串口排针（**从箭头方向数**）：
  - **第 1 孔 = 板子 TXD** → CH340 的 **RXD**
  - **第 3 孔 = 板子 RXD** → CH340 的 **TXD**
  - **GND** → CH340 的 **GND**（可以插金属螺丝孔/固定螺柱）
  - 不接 VCC/3.3V（板子自己供电）
- 网线：电脑网口 ↔ 新机 **LAN 口**（不要插 WAN 口）
- 电脑装好 Python 3 + `pyserial`（`pip install pyserial`）
- Windows 防火墙弹窗：**允许 python 访问网络**（TFTP 用 UDP 69）

---

## 三、刷法 A：新机首刷（要 TTL，脚本全自动）

适用：新拿到一台同型号 VS020（原厂固件），要刷成这套开源固件；或者救砖重刷。

1. 断电状态下把串口、网线接好，确认 CH340 在设备管理器里是 COMx。
2. 新机**通电**（原厂系统起来会进 Linux 或 U-Boot，都可以）。
3. 双击 **`一键刷机.bat`**（或 `python flash25_flash.py`）。脚本会：
   - 校验 `flash25.bin` 的 MD5（不对直接退出）；
   - 启动 TFTP 服务；
   - 串口探测：Linux 就 `reboot` 并连发回车打断 autoboot；U-Boot 登录框就自动 `admin`/`admin` 登录；
   - `ECNT>` 下 `setenv ipaddr/netmask/serverip` → `tftpboot 0x84000000 flash25.bin`；
   - 擦写：FIT `0xC0000`（0x3A0000）、squashfs `0xCE0000`（0x560000）、清 rootfs_data `0x1220000`（0x7A0000）；
   - 回读 `cmp.b` 校验 → `reset` → 采集 75 秒启动日志。
4. **成功标志**（日志里看到）：
   - `VERIFY_FIT=True`
   - `VERIFY_SQ=True`
   - `OK: 已启动到 root@OpenWrt shell，刷机完成！`
   全程约 3～4 分钟，**期间绝对不能断电**。
5. 日志：本文件夹 `_flash25.log`、`_bootfl25.log`。

刷完是默认配置（overlay 已清空）：电脑网线接 LAN，一般访问 `http://192.168.1.1` 设管理密码进 LuCI。

## 四、刷后配置恢复（和现在这台一致）

把桌面 `VS020_config_backup_2026-12-22_最新.tar.gz` 恢复进去即可（LuCI「系统 → 备份/升级 → 恢复配置」上传，或命令行 `sysupgrade -r`）。恢复后：
- LAN `192.168.2.1/24`，DHCP 池 100–249
- WiFi：`OpenWrt` / `88888888`（WPA2-PSK，2.4G ch1 HE20 + 5G ch36 HE80）
- root 密码 `88888888`
- 国家码 AU（2.4G 26dBm / 5G 23dBm）
- flow_offloading=1（软件流量分载）、packet_steering=1（RPS 双核分散）

---

## 五、刷法 B：已经是 OpenWrt 的机器，**无 TTL** 换内核（`flash25-fit.bin`）

只更新 kernel 分区（mtd3），不碰 squashfs（mtd4）和配置/overlay（mtd5），所以配置不丢。
（此路径已实测：`mtd -e kernel write` 后回读 `/dev/mtd3ro` 的 MD5 与源文件一致。）

在电脑上本文件夹里：
```
python -m http.server 8000
```
在路由器（SSH `root@192.168.2.1`，密码 88888888）里：先 `ipconfig` 看电脑网口 IP（假设 192.168.2.120）
```
wget http://192.168.2.120:8000/flash25-fit.bin -O /tmp/fit.bin
md5sum /tmp/fit.bin            # 应为 50dd313df7b62a310ddbcfb346996465
mtd -e kernel write /tmp/fit.bin kernel
md5sum /dev/mtd3ro             # 应为 50dd313df7b62a310ddbcfb346996465
```
然后断电重启（或 ssh 里 `reboot`）生效。下次开机就是新内核，配置都在。

**注意（踩过的坑）**：
- 不要用 LuCI「刷写固件」/`sysupgrade flash25.bin`：这套固件 board 名是 `airoha,en7523-ax3000-router`，镜像声明 `airoha,vs020`，实测 `sysupgrade -T` 报设备不支持；而且 `fit_do_upgrade` 依赖的 DT `chosen/rootdisk` 不存在，会失败。
- 全量替换 squashfs（换整个系统）还是用刷法 A（TTL+TFTP 整刷），稳定已验证。
- 别刷 `flash24.bin`（旧内核，TX 校验和 bug 还在，且会清配置）。

---

## 六、救砖 / 常见问题

| 现象 | 处理 |
|---|---|
| 启动卡在 `UserName:` | 串口里输 `admin` → 再输 `admin` 进 `ECNT>`，然后输 `run bootcmd` 回车即可继续启动；或用刷法 A 重刷 |
| 脚本打不开串口 | 看设备管理器 CH340 是 COM 几，改 `flash25_flash.py` 顶部 `DEFAULT_PORT` |
| TFTP 拉取失败 | ① 网线插的不是 LAN 口；② 防火墙没放行 python（UDP 69）；③ 别的程序占了 UDP 69 |
| `flash25.bin` MD5 不对 | 文件损坏，重新拷贝；正确 MD5 见上表 / `sha256sums.txt` |
| 串口无输出 | ① 检查 TX/RX 是否交叉（第1孔TXD→CH340 RXD、第3孔RXD→CH340 TXD）；② GND 是否接好（可接螺丝孔）；③ CH340 回环自测（短接 TX-RX 自发自收） |
| 想重来 | 断电重启后再跑 `一键刷机.bat`，可重复刷（脚本幂等） |

---

## 七、开源说明

- 固件基于 **OpenWrt**（GPL-2.0）与 **Linux 内核 6.18.66**（GPL-2.0）；内核改动以补丁形式放在 `patches/`（GPL-2.0），脚本（`flash25_flash.py`、`tftp_server.py`、`一键刷机.bat`）自由使用、修改、再分发（MIT）。
- 复现构建：在WSL Ubuntu-22.04 的构建树 `~/openwrt-src/openwrt`，把 `patches/*.patch` 放进 `target/linux/airoha/patches-6.18/`，再 `make -j8 target/linux/compile && make -j8 target/linux/install` 即可重出 `flash25.bin / flash25-fit.bin`。
- 校验：`flash25.bin` SHA256 `cb08ca49...442d18`；`flash25-fit.bin` SHA256 `a75f39ad...eaf6c10`（完整值见 `sha256sums.txt`）。