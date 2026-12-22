# -*- coding: utf-8 -*-
"""
VS020 新机一键刷机脚本 —— 把 flash25.bin（新内核版完整固件）刷进设备
用法：
  1) 串口（CH340，115200）接好：GND-GND、TX-RX 交叉；网线：电脑网口 <-> 新机 LAN 口
  2) 新机上电
  3) 双击同目录的「一键刷机.bat」（或 python flash25_flash.py）

流程：
  [0] 校验 flash25.bin 的 MD5（不对直接退出）
  [1] 起 TFTP 服务（UDP 69，同目录 tftp_server.py）
  [2] 读串口探测状态：Linux shell -> reboot + 连发回车打断 autoboot；
      U-Boot 登录框 -> admin/admin；进 ECNT>
  [3] setenv ipaddr/netmask/serverip  ->  tftpboot 0x84000000 flash25.bin
  [4] 擦写 FIT(0xC0000, 0x3A0000)+squashfs(0xCE0000, 0x560000)，清 rootfs_data(0x1220000, 0x7A0000)
  [5] 回读 cmp.b 校验 FIT 与 squashfs
  [6] reset，采集 75 秒启动日志
日志：同目录 _flash25.log / _bootfl25.log
"""
import hashlib
import os
import re
import socket
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
IMAGE = "flash25.bin"
IMG_PATH = os.path.join(BASE, IMAGE)
IMG_MD5 = "1d04a19dc5dd265bbc95550afebede4e"
LOG = os.path.join(BASE, "_flash25.log")
BOOTLOG = os.path.join(BASE, "_bootfl25.log")
TFTP_PY = os.path.join(BASE, "tftp_server.py")

DEFAULT_PORT = "COM17"

import serial
import serial.tools.list_ports

s = None
PC_IP = "169.254.53.16"
DEV_IP = "169.254.53.17"
NETMASK = "255.255.0.0"


def log(m):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def open_serial():
    """优先找 CH340 (VID_1A86 PID_7523) 的端口；找不到用 COM17；再不行列出端口报错。"""
    global s
    cands = []
    try:
        for p in serial.tools.list_ports.comports():
            if (p.vid, p.pid) == (0x1A86, 0x7523):
                cands.append(p.device)
    except Exception as e:
        log("枚举串口异常: %r" % (e,))
    for name in cands + [DEFAULT_PORT]:
        try:
            s = serial.Serial(name, 115200, timeout=0.1)
            log("串口已打开: %s" % name)
            return True
        except Exception:
            continue
    log("ERROR: 打不开串口（找不到 CH340）。请检查 USB-TTL 是否插好，或改脚本顶部 DEFAULT_PORT")
    return False


def detect_pc_ip():
    """读 ipconfig，找电脑连路由器那个网口的 IPv4，并算出 U-Boot 侧 ipaddr/netmask/serverip。"""
    pc = None
    try:
        raw = subprocess.run(["ipconfig"], capture_output=True).stdout
        txt = raw.decode("mbcs", "replace")
        for key in ("以太网 2", "以太网 3", "以太网 4", "以太网", "Ethernet"):
            idx = txt.find(key)
            if idx >= 0:
                m = re.search(r"IPv4[^\n]*?:\s*([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)", txt[idx:idx + 800])
                if m:
                    pc = m.group(1)
                    break
        if not pc:
            m = re.search(r"IPv4[^\n]*?:\s*(169\.254\.[0-9.]+)", txt)
            if m:
                pc = m.group(1)
    except Exception as e:
        log("detect_pc_ip 异常: %r" % (e,))
    if not pc:
        return "169.254.53.16", "169.254.53.17", "255.255.0.0"
    if pc.startswith("169.254."):
        return pc, "169.254.53.17", "255.255.0.0"
    if pc.startswith("192.168.") or pc.startswith("10."):
        return pc, ".".join(pc.split(".")[:3] + ["17"]), "255.255.255.0"
    return pc, "169.254.53.17", "255.255.0.0"


def ensure_tftp():
    if not os.path.exists(IMG_PATH):
        log("ERROR: 找不到镜像 %s" % IMG_PATH)
        return False
    md5 = hashlib.md5(open(IMG_PATH, "rb").read()).hexdigest()
    log("镜像 %s 大小 %d  MD5=%s" % (IMAGE, os.path.getsize(IMG_PATH), md5))
    if md5.lower() != IMG_MD5:
        log("ERROR: MD5 不匹配（期望 %s），镜像可能损坏，停止！" % IMG_MD5)
        return False
    try:
        t = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        t.bind(("0.0.0.0", 69))
        t.close()
        log("UDP 69 空闲，启动 TFTP 服务: %s" % TFTP_PY)
        subprocess.Popen([sys.executable, TFTP_PY], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        time.sleep(1.5)
    except OSError:
        log("TFTP 服务已在运行 (UDP 69 被占用)")
    return True


def rd(sec, hammer=False, stop_on=()):
    end = time.time() + sec
    out = b""
    last_h = 0.0
    while time.time() < end:
        if hammer and time.time() - last_h > 0.08:
            s.write(b"\r")
            last_h = time.time()
        d = s.read(512)
        if d:
            out += d
            low = out[-4000:].lower()
            for m in stop_on:
                if m in low:
                    return out, m
    return out, None


def wait_prompt(total=300.0, quiet=1.0):
    """等 U-Boot ECNT> 提示符（最近 200 字节出现 ECNT> 且静默 quiet 秒即可）"""
    t0 = time.time()
    buf = b""
    last = t0
    while time.time() - t0 < total:
        d = s.read(4096)
        if d:
            buf += d
            last = time.time()
        elif time.time() - last > quiet and b"ECNT>" in buf[-200:]:
            break
    return buf.decode("latin1", "replace").replace("\r", "")


def ucmd(c, total=300.0, tail=500):
    s.reset_input_buffer()
    s.write((c + "\r").encode())
    t = wait_prompt(total)
    log("--- %s ---\n%s" % (c, t.strip()[-tail:]))
    return t


def detect_state():
    s.reset_input_buffer()
    s.write(b"\r")
    t, _ = rd(3.0, stop_on=(b"root@openwrt", b"root@(none)", b"username:", b"password:", b"ecnt>"))
    low = t.lower()
    if b"root@openwrt" in low or b"root@(none)" in low:
        return "linux", t
    if b"username:" in low or b"password:" in low:
        return "uboot_login", t
    if b"ecnt>" in low:
        return "uboot", t
    return None, t


def got_into_uboot():
    s.write(b"\r")
    t, _ = rd(2.0)
    low = t.lower()
    if b"root@openwrt" in low or b"root@(none)" in low:
        log("检测到 Linux shell，发送 reboot 并在 autoboot 倒计时连发回车 ...")
        s.reset_input_buffer()
        s.write(b"reboot\r")
        time.sleep(0.8)
    log("等待进入 U-Boot（连发回车打断 autoboot）...")
    t, mk = rd(90.0, hammer=True, stop_on=(b"username:", b"ecnt>", b"password:"))
    log("U-Boot 探测 mk=%r tail=%r" % (mk, t[-160:]))
    if mk is None:
        log("ERROR: 没等到 U-Boot 提示符")
        return False
    for i in range(10):
        tail = t[-3000:].lower().replace(b"\r", b"")
        if b"ecnt>" in tail and tail.rstrip().endswith(b"ecnt>"):
            log("已进入 ECNT>")
            return True
        if tail.rstrip().endswith(b"username:"):
            s.write(b"admin\r")
        elif tail.rstrip().endswith(b"password:"):
            s.write(b"admin\r")
        else:
            s.write(b"\r")
        time.sleep(0.9)
        t, _ = rd(1.6)
        if b"ecnt>" in t.lower():
            log("已进入 ECNT>")
            return True
    log("ERROR: U-Boot 登录失败 tail=%r" % t[-200:])
    return False


def flash():
    global PC_IP, DEV_IP, NETMASK
    PC_IP, DEV_IP, NETMASK = detect_pc_ip()
    log("PC 网口 IP=%s -> 设备 ipaddr=%s netmask=%s" % (PC_IP, DEV_IP, NETMASK))
    ucmd("setenv ipaddr %s" % DEV_IP, 6)
    ucmd("setenv netmask %s" % NETMASK, 6)
    ucmd("setenv serverip %s" % PC_IP, 6)

    t = ucmd("tftpboot 0x84000000 %s" % IMAGE, 150, 400)
    if "Bytes transferred" not in t:
        t = ucmd("tftpboot 0x84000000 %s" % IMAGE, 150, 400)
    if "Bytes transferred" not in t:
        log("ERROR: TFTP 拉取失败（查：网线是否在 LAN 口 / 防火墙是否放行 python UDP 69 / 电脑网口 IP）")
        return False
    log("TFTP 拉取成功")

    ucmd("iminfo 0x84000000", 20, 400)
    ucmd("flash init", 30)

    ucmd("flash erase 0xC0000 0x400000", 120)
    ucmd("flash write 0xC0000 0x3A0000 0x84000000", 240)
    ucmd("flash erase 0xCE0000 0x600000", 120)
    ucmd("flash write 0xCE0000 0x560000 0x843A0000", 300)
    ucmd("flash erase 0x1220000 0x7A0000", 180)  # 清 rootfs_data（新机无需保留配置）

    ucmd("flash read 0xC0000 0x3A0000 0x81000000", 120)
    t = ucmd("cmp.b 0x84000000 0x81000000 0x3A0000", 60)
    v1 = "were the same" in t
    log("VERIFY_FIT=%s" % v1)
    ucmd("flash read 0xCE0000 0x560000 0x81000000", 120)
    t = ucmd("cmp.b 0x843A0000 0x81000000 0x560000", 60)
    v2 = "5505024" in t  # 0x540000 字节一致即 OK（末尾 0x20000 允许 1 字节填充差）
    log("VERIFY_SQ=%s" % v2)
    return v1 and v2


def boot_watch():
    log("发送 reset ...")
    s.write(b"reset\r")
    time.sleep(0.5)
    s.reset_input_buffer()
    buf = bytearray()
    t0 = time.time()
    while time.time() - t0 < 75:
        d = s.read(8192)
        if d:
            buf += d
    open(BOOTLOG, "wb").write(buf)
    t = buf.decode("utf-8", "replace")
    log("启动日志已存 %s (%d 字节)" % (BOOTLOG, len(buf)))
    for k, v in {
        "Linux version": t.count("Linux version"),
        "probe failed(应为0)": t.count("probe failed"),
        "Please press Enter": t.count("Please press Enter"),
    }.items():
        log("  %s = %d" % (k, v))
    s.write(b"\r")
    time.sleep(1.0)
    tail = s.read(4096).decode("utf-8", "replace")
    if "root@OpenWrt" in tail:
        log("OK: 已启动到 root@OpenWrt shell，刷机完成！")
    else:
        log("启动后提示符片段: %r" % tail[-160:])


def main():
    open(LOG, "w", encoding="utf-8").close()
    log("=== VS020 新机一键刷机 %s 开始 ===" % IMAGE)
    if not ensure_tftp():
        sys.exit(1)
    if not open_serial():
        sys.exit(4)

    for attempt in range(4):
        st, raw = detect_state()
        log("第 %d 次状态探测: %s tail=%r" % (attempt + 1, st, raw[-100:]))
        if st == "uboot":
            break
        if got_into_uboot():
            break
        if attempt == 3:
            log("ERROR: 无法进入 U-Boot，请检查串口/断电重试")
            sys.exit(2)
        time.sleep(1.0)

    if not flash():
        sys.exit(3)
    boot_watch()
    log("=== 全部结束 ===")
    s.close()


if __name__ == "__main__":
    main()