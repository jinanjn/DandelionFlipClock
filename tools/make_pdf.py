# -*- coding: utf-8 -*-
"""
极简零依赖 PDF 1.4 生成器：
- A4 页面、精确分页
- ASCII 字符用 Courier（严格等宽，适合代码），非 ASCII 字符用标准中文宋体 STSong-Light（UniGB-UCS2-H）
- 支持嵌入 PNG 图片（读取为 RGB 后经 zlib FlateDecode 写入 PDF Image XObject）
"""
import zlib

from pull_shot import read_png_rgb

PAGE_W = 595.28
PAGE_H = 841.89


def _esc_ascii(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _cjk_hex(s):
    out = []
    for ch in s:
        cp = ord(ch)
        if cp <= 0xFFFF:
            out.append("%04X" % cp)
        else:
            cp -= 0x10000
            hi = 0xD800 + (cp >> 10)
            lo = 0xDC00 + (cp & 0x3FF)
            out.append("%04X%04X" % (hi, lo))
    return "".join(out)


class PDFDoc:
    def __init__(self):
        self.pages = []  # list of dict(content=list[str], images=dict(name->path))

    def new_page(self):
        p = {"content": [], "images": {}}
        self.pages.append(p)
        return p

    @staticmethod
    def _ops_for_text(p, x, y_top_baseline, text, size=10, h=None, color=(0, 0, 0), mono_only=False):
        """y_top_baseline: 从页面顶部往下算的基线坐标。"""
        y_pdf = PAGE_H - y_top_baseline
        r, g, b = color
        # 分组成 ASCII / 非 ASCII 连续段
        segs = []
        cur_kind = None
        buf = []
        for ch in text:
            kind = "a" if ord(ch) < 128 else "u"
            if kind != cur_kind and buf:
                segs.append((cur_kind, "".join(buf)))
                buf = []
            cur_kind = kind
            buf.append(ch)
        if buf:
            segs.append((cur_kind, "".join(buf)))

        cx = x
        for kind, s in segs:
            if kind == "a":
                s_clean = s
                w = len(s_clean) * size * 0.6
                p["content"].append(
                    "BT %.3f %.3f %.3f rg /F1 %.2f Tf 1 0 0 1 %.2f %.2f Tm (%s) Tj ET"
                    % (r, g, b, size, cx, y_pdf, _esc_ascii(s_clean))
                )
                cx += w
            else:
                # 非 ASCII 段按字符逐个计算宽度（CJK/全角按 1em，其余窄符号按 0.55em）
                runs = []
                cur_full = None
                rb = []
                for ch in s:
                    full = (ord(ch) >= 0x2E80) or ch in "，。：；（）【】「」、！？—…《》·￥％＋－"
                    if cur_full is None or full == cur_full:
                        rb.append(ch)
                        cur_full = full
                    else:
                        runs.append((cur_full, "".join(rb)))
                        rb = [ch]
                        cur_full = full
                if rb:
                    runs.append((cur_full, "".join(rb)))
                for full, txt in runs:
                    p["content"].append(
                        "BT %.3f %.3f %.3f rg /F2 %.2f Tf 1 0 0 1 %.2f %.2f Tm <%s> Tj ET"
                        % (r, g, b, size, cx, y_pdf, _cjk_hex(txt))
                    )
                    cx += sum(size if (ord(ch) >= 0x2E80 or ch in "，。：；（）【】「」、！？—…《》·￥％＋－") else size * 0.55 for ch in txt)

    def text(self, x, y_top_baseline, s, size=10, color=(0, 0, 0)):
        self._ops_for_text(self.pages[-1], x, y_top_baseline, s, size, color=color)

    def rect_fill(self, x, y_top, w, h, color):
        r, g, b = color
        y_pdf = PAGE_H - y_top - h
        self.pages[-1]["content"].append("%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f" % (r, g, b, x, y_pdf, w, h))

    def line(self, x0, y0_top, x1, y1_top, width=0.5, color=(0.7, 0.7, 0.7)):
        r, g, b = color
        self.pages[-1]["content"].append(
            "%.2f w %.3f %.3f %.3f RG %.2f %.2f m %.2f %.2f l S" % (width, r, g, b, x0, PAGE_H - y0_top, x1, PAGE_H - y1_top)
        )

    def image(self, png_path, x, y_top, max_w, max_h):
        """在 [x, y_top] 左上角区域内等比放置图片，返回实际绘制高度。"""
        w, h, rgba = read_png_rgb(png_path)
        scale = min(max_w / float(w), max_h / float(h))
        dw, dh = w * scale, h * scale
        p = self.pages[-1]
        key = "Im%d" % (len(p["images"]) + 1)
        p["images"][key] = png_path
        y_pdf = PAGE_H - y_top - dh
        p["content"].append("q %.2f 0 0 %.2f %.2f %.2f cm /%s Do Q" % (dw, dh, x, y_pdf, key))
        return dh

    def save(self, out_path):
        objs = []  # list of bytes body (without "N 0 obj")

        def add_obj(body_bytes):
            objs.append(body_bytes)
            return len(objs)  # 1-based object id

        # 预分配字体对象 id: 1=Catalog, 2=Pages, 3=F1 Courier, 4=F2 Type0, 5=CIDFont, 6=FontDesc
        catalog_id = add_obj(b"<< /Type /Catalog /Pages 2 0 R >>")
        pages_id_placeholder = add_obj(b"")  # 后面回填

        add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
        add_obj(b"<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light /Encoding /UniGB-UCS2-H /DescendantFonts [5 0 R] >>")
        add_obj(b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light /CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 4 >> /FontDescriptor 6 0 R /DW 1000 >>")
        add_obj(b"<< /Type /FontDescriptor /FontName /STSong-Light /Flags 6 /FontBBox [-25 -254 1000 880] /ItalicAngle 0 /Ascent 880 /Descent -120 /CapHeight 880 /StemV 58 >>")

        kid_ids = []
        img_cache = {}

        for p in self.pages:
            xobj_entries = []
            for key, path in p["images"].items():
                if path not in img_cache:
                    w, h, rgba = read_png_rgb(path)
                    rgb = bytearray(w * h * 3)
                    rgb[0::3] = bytes(rgba[0::4])
                    rgb[1::3] = bytes(rgba[1::4])
                    rgb[2::3] = bytes(rgba[2::4])
                    comp = zlib.compress(bytes(rgb), 6)
                    body = ("<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n" % (w, h, len(comp))).encode("ascii") + comp + b"\nendstream"
                    img_id = add_obj(body)
                    img_cache[path] = img_id
                xobj_entries.append("/%s %d 0 R" % (key, img_cache[path]))

            cstream = zlib.compress(("\n".join(p["content"]) + "\n").encode("ascii"), 6)
            content_body = ("<< /Filter /FlateDecode /Length %d >>\nstream\n" % len(cstream)).encode("ascii") + cstream + b"\nendstream"
            content_id = add_obj(content_body)

            xobj_str = (" /XObject << %s >>" % " ".join(xobj_entries)) if xobj_entries else ""
            page_dict = (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
                "/Resources << /Font << /F1 3 0 R /F2 4 0 R >>%s >> /Contents %d 0 R >>"
                % (PAGE_W, PAGE_H, xobj_str, content_id)
            ).encode("ascii")
            kid_ids.append(add_obj(page_dict))

        objs[pages_id_placeholder - 1] = ("<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join("%d 0 R" % i for i in kid_ids), len(kid_ids))).encode("ascii")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, body in enumerate(objs, start=1):
            offsets.append(len(out))
            out.extend(("%d 0 obj\n" % idx).encode("ascii"))
            out.extend(body)
            out.extend(b"\nendobj\n")
        xref_pos = len(out)
        out.extend(("xref\n0 %d\n" % (len(objs) + 1)).encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(("%010d 00000 n \n" % off).encode("ascii"))
        out.extend(("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref_pos)).encode("ascii"))
        with open(out_path, "wb") as f:
            f.write(out)
