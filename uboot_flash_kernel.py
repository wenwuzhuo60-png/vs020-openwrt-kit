# -*- coding: utf-8 -*-
"""进入 U-Boot ECNT>，通过 TFTP 把 flash25-fit-wed.bin 写入 kernel 分区（仅 0xC0000 长度 0x3A0000）。
用法：先启动同目录 tftp_server.py，再运行本脚本，然后给路由器断电重上电。
"""
import os
import time
import serial

PORT = "COM17"
PC_IP = "169.254.53.16"
DEV_IP = "169.254.53.17"
NETMASK = "255.255.0.0"
IMAGE = "flash25-fit-wed.bin"
BASE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(BASE, "uboot_flash_kernel.log")
STATUS = os.path.join(BASE, "uboot_flash_status.txt")


def log(m):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def set_status(s):
    with open(STATUS, "w", encoding="utf-8") as f:
        f.write(s)


def wait_prompt(s, total=120.0, quiet=0.5):
    t0 = time.time()
    buf = b""
    last = t0
    while time.time() - t0 < total:
        d = s.read(4096)
        if d:
            buf += d
            last = time.time()
        elif time.time() - last > quiet and b"ECNT>" in buf[-240:]:
            break
    return buf.decode("latin1", "replace").replace("\r", "")


def ucmd(s, c, total=120.0, tail=800):
    s.reset_input_buffer()
    s.write((c + "\r").encode())
    t = wait_prompt(s, total)
    log("--- %s ---\n%s" % (c, t.strip()[-tail:]))
    return t


def main():
    open(LOG, "w", encoding="utf-8").close()
    set_status("WAITING_POWERON")
    log("=== 打开串口 %s，等待路由器断电重上电并打断 autoboot ===" % PORT)
    s = serial.Serial(PORT, 115200, timeout=0.1)
    time.sleep(0.2)
    s.reset_input_buffer()

    t0 = time.time()
    last_h = 0.0
    got = False
    buf = b""
    while time.time() - t0 < 7200:
        if time.time() - last_h > 0.08:
            try:
                s.write(b"\r")
            except Exception:
                pass
            last_h = time.time()
        d = s.read(4096)
        if d:
            buf += d
            if len(buf) > 100000:
                buf = buf[-8000:]
        low = buf[-4000:].lower().replace(b"\r", b"")
        if low.rstrip().endswith(b"ecnt>"):
            got = True
            log("检测到 ECNT> 提示符")
            break
        if b"username:" in low or b"password:" in low:
            # 停止连发回车，进入登录
            log("检测到 U-Boot 登录框，发送 admin/admin")
            state_buf = low
            for i in range(12):
                tail = state_buf.rstrip()
                if tail.endswith(b"ecnt>"):
                    got = True
                    break
                if tail.endswith(b"username:"):
                    s.write(b"admin\r")
                elif tail.endswith(b"password:"):
                    s.write(b"admin\r")
                else:
                    s.write(b"\r")
                time.sleep(0.8)
                t, _ = read_for(s, 1.8)
                state_buf = (state_buf + t.lower().replace(b"\r", b""))[-4000:]
                if b"ecnt>" in state_buf[-300:]:
                    got = True
                    break
            break
        time.sleep(0.02)
    if not got:
        log("ERROR: 未进入 ECNT>（超时或未上电）")
        set_status("FAILED_NO_UBOOT")
        s.close()
        return

    set_status("IN_UBOOT")
    time.sleep(0.4)
    s.reset_input_buffer()

    ucmd(s, "setenv ipaddr %s" % DEV_IP, 10)
    ucmd(s, "setenv netmask %s" % NETMASK, 10)
    ucmd(s, "setenv serverip %s" % PC_IP, 10)

    t = ucmd(s, "tftpboot 0x84000000 %s" % IMAGE, 90, 1200)
    if "Bytes transferred" not in t and "Loading" not in t:
        t = ucmd(s, "tftpboot 0x84000000 %s" % IMAGE, 90, 1200)
    if "Bytes transferred" not in t:
        log("ERROR: TFTP 拉取失败")
        set_status("FAILED_TFTP")
        s.close()
        return
    log("TFTP 拉取成功")

    ucmd(s, "iminfo 0x84000000", 15, 1200)
    ucmd(s, "flash init", 20)
    ucmd(s, "flash erase 0xC0000 0x400000", 120, 600)
    ucmd(s, "flash write 0xC0000 0x3A0000 0x84000000", 240, 600)
    ucmd(s, "flash read 0xC0000 0x3A0000 0x81000000", 120, 600)
    t = ucmd(s, "cmp.b 0x84000000 0x81000000 0x3A0000", 60, 1200)
    ok = "were the same" in t or "Total of" in t and "same" in t
    log("VERIFY_KERNEL=%s" % ok)
    set_status("DONE_OK" if ok else "FAILED_VERIFY")
    log("=== 完成，状态=%s（保持 ECNT>，等待手动断电重启或检查） ===" % ("OK" if ok else "FAILED"))
    s.close()


def read_for(s, sec):
    end = time.time() + sec
    out = b""
    while time.time() < end:
        d = s.read(4096)
        if d:
            out += d
    return out, None


if __name__ == "__main__":
    main()