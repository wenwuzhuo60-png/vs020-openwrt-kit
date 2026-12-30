# -*- coding: utf-8 -*-
"""VS020 刷机用最小 TFTP 服务（UDP 69，支持 blksize/tsize OACK）。
强化：较小块 + 短超时重传 + 容忍重复 ACK / 客户端重发 RRQ。
ROOT = 本脚本所在目录（即 flash25.bin 放在同目录）。"""
import os
import socket
import struct
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
BIND = ("0.0.0.0", 69)
MAX_BLKSIZE = 1024
BLK_TIMEOUT = 1.0
MAX_RETRY = 20


def parse_rrq(data):
    parts = data[2:].split(b"\x00")
    fname = parts[0].decode("utf-8", "replace")
    mode = parts[1].decode("ascii", "replace") if len(parts) > 1 else "octet"
    opts = {}
    rest = [p for p in parts[2:] if p]
    for i in range(0, len(rest) - 1, 2):
        opts[rest[i].decode("ascii", "replace").lower()] = rest[i + 1].decode("ascii", "replace")
    return fname, mode, opts


def recv_packet(srv):
    a, _ = srv.recvfrom(4096)
    if len(a) >= 4:
        op, arg = struct.unpack("!HH", a[:4])
        return op, arg, a
    return None, None, a


def serve(srv, addr, data):
    fname, mode, opts = parse_rrq(data)
    path = os.path.join(ROOT, os.path.basename(fname))
    print("[RRQ] %s from %s opts=%s" % (fname, addr, opts), flush=True)
    if not os.path.isfile(path):
        srv.sendto(struct.pack("!HH", 5, 1) + b"not found\x00", addr)
        return

    size = os.path.getsize(path)
    blksize = min(int(opts.get("blksize", 512)), MAX_BLKSIZE)

    if opts:
        oack = struct.pack("!H", 6)
        for k in ("blksize", "tsize", "timeout"):
            if k in opts:
                v = str(size) if k == "tsize" else (str(blksize) if k == "blksize" else opts[k])
                oack += k.encode() + b"\x00" + v.encode() + b"\x00"
        acked = False
        for _ in range(10):
            srv.sendto(oack, addr)
            srv.settimeout(BLK_TIMEOUT)
            t_end = time.time() + BLK_TIMEOUT
            while time.time() < t_end:
                try:
                    op, arg, _ = recv_packet(srv)
                except socket.timeout:
                    break
                if op == 4 and arg == 0:
                    acked = True
                    break
                if op == 1:
                    # 客户端重发 RRQ：直接重新 ACK OACK
                    srv.sendto(oack, addr)
                    t_end = time.time() + BLK_TIMEOUT
            if acked:
                break
        if not acked:
            print("[WARN] OACK not acked", flush=True)
            return
        print("[OACK] blksize=%d tsize=%d" % (blksize, size), flush=True)

    with open(path, "rb") as f:
        blk = 1
        total = 0
        t0 = time.time()
        while True:
            chunk = f.read(blksize)
            pkt = struct.pack("!HH", 3, blk & 0xFFFF) + chunk
            sent = False
            for attempt in range(MAX_RETRY):
                srv.sendto(pkt, addr)
                t_end = time.time() + BLK_TIMEOUT
                while time.time() < t_end:
                    srv.settimeout(max(0.05, t_end - time.time()))
                    try:
                        op, arg, _ = recv_packet(srv)
                    except socket.timeout:
                        break
                    if op == 4 and arg == (blk & 0xFFFF):
                        sent = True
                        break
                    if op == 1:
                        # RRQ 重发：客户端可能已丢弃旧会话；继续重发当前块
                        break
                    # 其它（重复 ACK 等）忽略
                if sent:
                    break
            if not sent:
                print("[ERR] no ack blk %d at %.1fs, abort transfer" % (blk, time.time() - t0), flush=True)
                return
            total += len(chunk)
            if blk % 500 == 0:
                print("  blk %d (%.0f%%) %.1fs" % (blk, 100.0 * total / size, time.time() - t0), flush=True)
            if len(chunk) < blksize:
                break
            blk = (blk + 1) & 0xFFFF
    print("[DONE] %s %d bytes in %.1fs" % (fname, total, time.time() - t0), flush=True)


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
    except Exception:
        pass
    srv.bind(BIND)
    print("TFTP+OACK ready on %s:%d root=%s maxblk=%d" % (BIND[0], BIND[1], ROOT, MAX_BLKSIZE), flush=True)
    while True:
        try:
            data, addr = srv.recvfrom(4096)
        except Exception:
            continue
        if len(data) < 4:
            continue
        op = struct.unpack("!H", data[:2])[0]
        if op != 1:
            continue
        try:
            serve(srv, addr, data)
        except Exception as e:
            print("[ERR]", e, flush=True)


if __name__ == "__main__":
    main()