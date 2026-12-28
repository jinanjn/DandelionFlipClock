# -*- coding: utf-8 -*-
"""从指定设备拉取截图并保存（支持将 MTK 竖屏面板帧缓冲逆时针旋转 90 度转正）。"""
import os
import shutil
import struct
import subprocess
import sys
import zlib

ADB = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
TMP = r"C:\Users\Administrator\AppData\Local\Temp\fc_shots"


def write_png(path, w, h, rgba):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(rgba[y * w * 4:(y + 1) * w * 4])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(out)


def read_png_rgb(path):
    d = open(path, "rb").read()
    w, h = struct.unpack(">II", d[16:24])
    bit_depth, ctype = d[24], d[25]
    assert bit_depth == 8 and ctype in (2, 6), f"unsupported ctype={ctype}"
    bpp = 3 if ctype == 2 else 4
    pos = 8
    idat = bytearray()
    while pos < len(d):
        ln = struct.unpack(">I", d[pos:pos + 4])[0]
        tag = d[pos + 4:pos + 8]
        data = d[pos + 8:pos + 8 + ln]
        if tag == b"IDAT":
            idat.extend(data)
        pos += 12 + ln
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    rows = []
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        row = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xff
        elif ft == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xff
        elif ft == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xff
        elif ft == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xff
        rows.append(row)
        prev = row
    rgba = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            s = x * bpp
            o = (y * w + x) * 4
            rgba[o] = rows[y][s]
            rgba[o + 1] = rows[y][s + 1]
            rgba[o + 2] = rows[y][s + 2]
            rgba[o + 3] = 255
    return w, h, rgba


def rotate_ccw90(w, h, rgba):
    # 新图宽 h、高 w：原图右列变新图第一行
    nw, nh = h, w
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        for x in range(nw):
            sx = y
            sy = (h - 1) - x
            so = (sy * w + sx) * 4
            do = (y * nw + x) * 4
            out[do:do + 4] = rgba[so:so + 4]
    return nw, nh, out


def main():
    serial = sys.argv[1]
    out_path = sys.argv[2]
    rotate = len(sys.argv) > 3 and sys.argv[3] == "rot"
    os.makedirs(TMP, exist_ok=True)
    remote = "/sdcard/_fc_cap.png"
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    subprocess.run([ADB, "-s", serial, "shell", f"screencap -p > {remote}"], check=True, env=env, timeout=15)
    local_raw = os.path.join(TMP, serial + "_raw.png")
    subprocess.run([ADB, "-s", serial, "pull", remote, local_raw], check=True, env=env, timeout=15)
    subprocess.run([ADB, "-s", serial, "shell", "rm", remote], env=env, timeout=10)
    if rotate:
        w, h, rgba = read_png_rgb(local_raw)
        nw, nh, nrgba = rotate_ccw90(w, h, rgba)
        write_png(out_path, nw, nh, nrgba)
        print(f"saved rotated {nw}x{nh} -> {out_path}")
    else:
        shutil.copyfile(local_raw, out_path)
        print(f"saved {out_path} ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()
