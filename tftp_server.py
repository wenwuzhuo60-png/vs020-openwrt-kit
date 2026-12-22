# -*- coding: utf-8 -*-
"""VS020 刷机用最小 TFTP 服务（UDP 69，支持 blksize/tsize OACK）。
ROOT = 本脚本所在目录（即 flash25.bin 放在同目录）。"""
import os
import socket
import struct
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BIND = ("0.0.0.0", 69)
MAX_BLKSIZE = 1468


def parse_rrq(data):
    parts = data[2:].split(b"\x00")
    fname = parts[0].decode("utf-8", "replace")
    mode = parts[1].decode("ascii", "replace") if len(parts) > 1 else "octet"
    opts = {}
    rest = [p for p in parts[2:] if p]
    for i in range(0, len(rest) - 1, 2):
        opts[rest[i].decode("ascii", "replace").lower()] = rest[i + 1].decode("ascii", "replace")
    return fname, mode, opts


def serve(srv, addr, data):
    fname, mode, opts = parse_rrq(data)
    path = os.path.join(ROOT, os.path.basename(fname))
    print("[RRQ] %s from %s opts=%s" % (fname, addr, opts))
    sys.stdout.flush()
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
        for _ in range(8):
            srv.sendto(oack, addr)
            srv.settimeout(3.0)
            try:
                a, _ = srv.recvfrom(2048)
                if len(a) >= 4:
                    op, blk = struct.unpack("!HH", a[:4])
                    if op == 4 and blk == 0:
                        acked = True
                        break
            except socket.timeout:
                continue
        if not acked:
            print("[WARN] OACK not acked, falling back to plain 512")
            blksize = 512
        else:
            print("[OACK] blksize=%d tsize=%d" % (blksize, size))
            sys.stdout.flush()

    with open(path, "rb") as f:
        blk = 1
        total = 0
        while True:
            chunk = f.read(blksize)
            pkt = struct.pack("!HH", 3, blk & 0xFFFF) + chunk
            sent = False
            for attempt in range(10):
                srv.sendto(pkt, addr)
                srv.settimeout(3.0)
                try:
                    a, _ = srv.recvfrom(2048)
                    if len(a) >= 4:
                        op, ab = struct.unpack("!HH", a[:4])
                        if op == 4 and ab == (blk & 0xFFFF):
                            sent = True
                            break
                except socket.timeout:
                    continue
            if not sent:
                print("[ERR] no ack blk %d, abort transfer" % blk)
                sys.stdout.flush()
                return
            total += len(chunk)
            if blk % 2000 == 0:
                print("  blk %d (%.0f%%)" % (blk, 100.0 * total / size))
                sys.stdout.flush()
            if len(chunk) < blksize:
                break
            blk = (blk + 1) & 0xFFFF
    print("[DONE] %s %d bytes" % (fname, total))
    sys.stdout.flush()


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(BIND)
    print("TFTP+OACK ready on %s:%d root=%s" % (BIND[0], BIND[1], ROOT))
    print("files:", [f for f in os.listdir(ROOT) if f.endswith(".bin")])
    sys.stdout.flush()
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
            print("[ERR]", e)
            sys.stdout.flush()


if __name__ == "__main__":
    main()