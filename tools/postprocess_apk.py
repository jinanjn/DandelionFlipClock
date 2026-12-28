# -*- coding: utf-8 -*-
"""检查并修正 APK 内 zip 条目路径分隔符（Windows aapt2 反斜杠兼容处理）。"""
import os
import shutil
import sys
import zipfile


def main(apk_path, classes_dex):
    tmp_path = apk_path + ".tmp"
    fixed = []
    with zipfile.ZipFile(apk_path, "r") as zin:
        names = []
        for info in zin.infolist():
            norm = info.filename.replace("\\", "/")
            names.append(norm)
            if norm != info.filename:
                fixed.append((info.filename, norm))
        # 确保 classes.dex 和 assets 存在
        if "assets/clock/index.html" not in names or "assets/clock/clock.json" not in names:
            raise SystemExit("ERROR: APK 缺少 assets/clock 资源！实际条目: " + repr(names))

        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                norm = info.filename.replace("\\", "/")
                if norm == "classes.dex":
                    continue
                data = zin.read(info)
                # resources.arsc 通常不压缩以加速读取（非必须），保持原压缩类型
                zi = zipfile.ZipInfo(norm, date_time=info.date_time)
                zi.compress_type = zipfile.ZIP_STORED if norm == "resources.arsc" else zipfile.ZIP_DEFLATED
                zi.external_attr = info.external_attr
                zout.writestr(zi, data)
            with open(classes_dex, "rb") as f:
                zout.writestr("classes.dex", f.read(), compress_type=zipfile.ZIP_DEFLATED)
    shutil.move(tmp_path, apk_path)
    print("APK 条目规范化完成，修正反斜杠条目数:", len(fixed))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
