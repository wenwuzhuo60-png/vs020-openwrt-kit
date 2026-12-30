#!/bin/bash
# Build VS020 rootfs v3 (mtd4 squashfs) with Linux 6.18.71 kernel modules
set -euo pipefail

SRC=/mnt/d/Desktop/VS020_work/backup_vs020_20261228/mtd4_rootfs.bin
OUT_DIR=/mnt/d/Desktop/VS020_work/flash26_v3
WORK=/home/builder/flash26_rootfs_v3
HOST=/home/builder/openwrt-src/staging_dir/host/bin
FSTOOLS=/home/builder/openwrt-src/build_dir/target-arm_cortex-a7_musl_eabi/fstools-2026.11.28~b5f65a44
KDIR=/home/builder/openwrt-src/build_dir/target-arm_cortex-a7_musl_eabi/linux-airoha_en7523
KVER=6.18.71
OUT_RAW="$OUT_DIR/flash26-rootfs-v3-raw.squashfs"
OUT="$OUT_DIR/flash26-rootfs-v3.bin"

mkdir -p "$OUT_DIR"
rm -rf "$WORK"
"$HOST/unsquashfs4" -d "$WORK" "$SRC" >/dev/null

# remove old kernel modules and install freshly built 6.18.71 modules
rm -rf "$WORK/lib/modules/6.18.66" "$WORK/lib/modules/$KVER"
mkdir -p "$WORK/lib/modules/$KVER"
find /home/builder/openwrt-src/build_dir/target-arm_cortex-a7_musl_eabi \
  -path '*ipkg-arm_cortex-a7*' -path "*/$KVER/*" -name '*.ko' \
  -exec cp -f {} "$WORK/lib/modules/$KVER/" \;
CNT=$(find "$WORK/lib/modules/$KVER" -maxdepth 1 -name '*.ko' | wc -l)
echo "modules copied: $CNT"
[ "$CNT" -ge 56 ] || { echo "too few modules: $CNT"; exit 1; }
if [ -f "$KDIR/linux-$KVER/modules.builtin" ]; then
  cp -f "$KDIR/linux-$KVER/modules.builtin" "$WORK/lib/modules/$KVER/modules.builtin"
fi
if [ -f "$KDIR/linux-$KVER/modules.builtin.modinfo" ]; then
  cp -f "$KDIR/linux-$KVER/modules.builtin.modinfo" "$WORK/lib/modules/$KVER/modules.builtin.modinfo"
fi
for f in "$WORK/lib/modules/$KVER"/*.ko; do
  vm=$(strings "$f" | grep -m1 '^vermagic=' || true)
  case "$vm" in
    *"$KVER"*) ;;
    *) echo "vermagic mismatch: $f -> $vm"; exit 1;;
  esac
done
echo "vermagic OK for all modules"

# replace preinit hook
install -m 0755 /mnt/d/Desktop/VS020_work/flash26/79_ubi_attach "$WORK/lib/preinit/79_ubi_attach"

# install EN7523 NPU firmware into squashfs so NPU probes before extroot mount
mkdir -p "$WORK/lib/firmware/airoha"
install -m 0644 /mnt/d/Desktop/VS020_work/flash26/npu_fw/en7523_npu_rv32.bin "$WORK/lib/firmware/airoha/en7523_npu_rv32.bin"
install -m 0644 /mnt/d/Desktop/VS020_work/flash26/npu_fw/en7523_npu_data.bin "$WORK/lib/firmware/airoha/en7523_npu_data.bin"

# install block-mount pieces
STRIP=/home/builder/openwrt-src/staging_dir/toolchain-arm_cortex-a7_gcc-15.3.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-strip
install -m 0755 "$FSTOOLS/block" "$WORK/sbin/block"
"$STRIP" "$WORK/sbin/block"
install -m 0644 "$FSTOOLS/libblkid-tiny.so" "$WORK/lib/libblkid-tiny.so"
"$STRIP" "$WORK/lib/libblkid-tiny.so"

mkdir -p "$WORK/etc/init.d" "$WORK/etc/uci-defaults" "$WORK/etc/config" "$WORK/etc/hotplug.d/block"
PKG_SRC=/home/builder/openwrt-src/package/system/fstools/files
install -m 0755 "$PKG_SRC/fstab.init" "$WORK/etc/init.d/fstab"
install -m 0644 "$PKG_SRC/fstab.default" "$WORK/etc/uci-defaults/10-fstab"
install -m 0644 "$PKG_SRC/mount.hotplug" "$WORK/etc/hotplug.d/block/10-mount"
install -m 0644 "$PKG_SRC/media-change.hotplug" "$WORK/etc/hotplug.d/block/00-media-change"
install -m 0644 /mnt/d/Desktop/VS020_work/flash26/fstab "$WORK/etc/config/fstab"

for f in lib/preinit/79_ubi_attach lib/firmware/airoha/en7523_npu_rv32.bin lib/firmware/airoha/en7523_npu_data.bin sbin/block lib/libblkid-tiny.so etc/config/fstab etc/init.d/fstab; do
  [ -e "$WORK/$f" ] || { echo "MISSING $f"; exit 1; }
done
sh -n "$WORK/lib/preinit/79_ubi_attach"

"$HOST/mksquashfs4" "$WORK" "$OUT_RAW" \
  -noappend -nopad -root-owned -no-xattrs \
  -comp xz -Xpreset 9 -Xe -Xlc 0 -Xlp 2 -Xpb 2 -Xbcj arm \
  -b 262144 -p '/dev d 755 0 0' -p '/dev/console c 600 0 0 5 1' \
  -block-readers 4 -small-readers 4 >/dev/null

python3 - "$OUT_RAW" "$OUT" <<'PY'
import sys
raw, out = sys.argv[1], sys.argv[2]
data = open(raw, 'rb').read()
limit = 13500416
print('raw squashfs bytes:', len(data), 'rootfs limit:', limit)
assert len(data) <= limit, (len(data), limit)
open(out, 'wb').write(data + b'\xff' * (limit - len(data)))
print('padded bytes:', limit)
PY

ls -lh "$OUT_RAW" "$OUT"
md5sum "$OUT_RAW" "$OUT"