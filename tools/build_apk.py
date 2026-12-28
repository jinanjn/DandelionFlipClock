# -*- coding: utf-8 -*-
"""
蒲公英翻页时钟独立构建脚本（纯 Python + JDK17 + Android build-tools，无需 Gradle / PowerShell）。
特点：
- 在系统临时目录的纯英文路径下构建，规避 Windows aapt2 对中文路径的兼容问题；
- 直接 java -cp 调用 d8.jar / apksigner.jar，避免 .bat 编码与 shell 差异；
- v1 + v2 双签名，输出 APK 与 SHA256SUMS.txt 到 outputs/。
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK = os.path.join(os.environ.get("LOCALAPPDATA", r"C:\Users\Administrator\AppData\Local"), "Android", "Sdk")
BT = os.path.join(SDK, "build-tools", "36.1.0")


def find_jdk():
    cands = [
        os.environ.get("JAVA_HOME"),
        r"D:\AIwork\_tools\jdk17\jdk-17.0.20.1+1",
        r"C:\Program Files\Android\Android Studio\jbr",
    ]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "bin", "javac.exe")):
            return c
    raise SystemExit("未找到 JDK 17，请设置 JAVA_HOME")


def run(cmd, env=None):
    print("+ " + " ".join('"' + c + '"' if " " in c else c for c in cmd[:4]) + (" ... (%d args)" % len(cmd) if len(cmd) > 6 else ""))
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        raise SystemExit("命令失败，返回码 %d: %s" % (r.returncode, cmd[0]))


def read_props(path):
    props = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                props[k.strip()] = v
    return props


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version-code", default="1")
    ap.add_argument("--version-name", default="1.0.0")
    args = ap.parse_args()

    jdk = find_jdk()
    java = os.path.join(jdk, "bin", "java.exe")
    javac = os.path.join(jdk, "bin", "javac.exe")
    plat_src = os.path.join(ROOT, "platform", "android-35", "android.jar")
    props_path = os.path.join(ROOT, "keystore", "keystore.properties")
    for p in [BT, plat_src, props_path]:
        if not os.path.exists(p):
            raise SystemExit("缺少依赖: " + p)

    props = read_props(props_path)
    ks_path = os.path.join(ROOT, props["storeFile"].replace("/", os.sep))

    build = os.path.join(tempfile.gettempdir(), "flipclock_apk_build")
    if os.path.exists(build):
        shutil.rmtree(build)
    for sub in ["app", "classes", "gen", "dex", "platform"]:
        os.makedirs(os.path.join(build, sub), exist_ok=True)

    plat_b = os.path.join(build, "platform", "android.jar")
    shutil.copyfile(plat_src, plat_b)
    shutil.copytree(os.path.join(ROOT, "app", "res"), os.path.join(build, "app", "res"))
    shutil.copytree(os.path.join(ROOT, "app", "assets"), os.path.join(build, "app", "assets"))
    shutil.copytree(os.path.join(ROOT, "app", "src"), os.path.join(build, "app", "src"))

    with open(os.path.join(ROOT, "app", "AndroidManifest.xml"), "r", encoding="utf-8") as f:
        mf = f.read()
    mf = re.sub(r'android:versionCode="\d+"', 'android:versionCode="%s"' % args.version_code, mf)
    mf = re.sub(r'android:versionName="[^"]+"', 'android:versionName="%s"' % args.version_name, mf)
    mf_b = os.path.join(build, "app", "AndroidManifest.xml")
    with open(mf_b, "w", encoding="utf-8", newline="\n") as f:
        f.write(mf)

    ks_b = os.path.join(build, "release.keystore")
    shutil.copyfile(ks_path, ks_b)

    env = dict(os.environ)
    env["JAVA_HOME"] = jdk
    env["JAVA_TOOL_OPTIONS"] = "-Dfile.encoding=UTF-8"
    env["PATH"] = os.path.join(jdk, "bin") + os.pathsep + env.get("PATH", "")

    print("=== [1/6] aapt2 compile & link ===")
    run([os.path.join(BT, "aapt2.exe"), "compile", "--dir", os.path.join(build, "app", "res"),
         "-o", os.path.join(build, "res.zip")], env)
    unsigned = os.path.join(build, "unsigned.apk")
    run([os.path.join(BT, "aapt2.exe"), "link", "-o", unsigned, "-I", plat_b,
         "--manifest", mf_b, os.path.join(build, "res.zip"), "--java", os.path.join(build, "gen"),
         "-A", os.path.join(build, "app", "assets"),
         "--min-sdk-version", "19", "--target-sdk-version", "35",
         "--version-code", args.version_code, "--version-name", args.version_name], env)

    print("=== [2/6] javac ===")
    srcs = []
    for base in [os.path.join(build, "gen"), os.path.join(build, "app", "src")]:
        for dp, _, fns in os.walk(base):
            for fn in fns:
                if fn.endswith(".java"):
                    srcs.append(os.path.join(dp, fn))
    src_list = os.path.join(build, "sources.txt")
    with open(src_list, "w", encoding="utf-8") as f:
        f.write("\n".join(srcs))
    run([javac, "-encoding", "UTF-8", "-source", "8", "-target", "8", "-nowarn", "-Xlint:-options",
         "-bootclasspath", plat_b, "-classpath", plat_b, "-d", os.path.join(build, "classes"),
         "@" + src_list], env)

    print("=== [3/6] d8 (min-api 19) ===")
    cls = []
    for dp, _, fns in os.walk(os.path.join(build, "classes")):
        for fn in fns:
            if fn.endswith(".class"):
                cls.append(os.path.join(dp, fn))
    run([java, "-cp", os.path.join(BT, "lib", "d8.jar"), "com.android.tools.r8.D8",
         "--release", "--min-api", "19", "--lib", plat_b, "--output", os.path.join(build, "dex")] + cls, env)

    print("=== [4/6] Normalize zip entries ===")
    run([sys.executable, os.path.join(ROOT, "tools", "postprocess_apk.py"), unsigned,
         os.path.join(build, "dex", "classes.dex")], env)

    print("=== [5/6] zipalign & apksigner (v1 + v2) ===")
    aligned = os.path.join(build, "aligned.apk")
    run([os.path.join(BT, "zipalign.exe"), "-f", "-p", "4", unsigned, aligned], env)

    out_dir = os.path.join(ROOT, "outputs")
    os.makedirs(out_dir, exist_ok=True)
    fname = "DandelionFlipClock-v%s-android4.4plus.apk" % args.version_name
    out_apk = os.path.join(out_dir, fname)
    signed_b = os.path.join(build, "release-signed.apk")
    run([java, "-cp", os.path.join(BT, "lib", "apksigner.jar"), "com.android.apksigner.ApkSignerTool",
         "sign", "--ks", ks_b,
         "--ks-pass", "pass:" + props["storePassword"],
         "--key-pass", "pass:" + props["keyPassword"],
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--out", signed_b, aligned], env)
    shutil.copyfile(signed_b, out_apk)

    print("=== [6/6] Verify signature & SHA-256 ===")
    run([java, "-cp", os.path.join(BT, "lib", "apksigner.jar"), "com.android.apksigner.ApkSignerTool",
         "verify", "--print-certs", signed_b], env)

    sha = hashlib.sha256(open(out_apk, "rb").read()).hexdigest()
    with open(os.path.join(out_dir, "SHA256SUMS.txt"), "w", encoding="ascii") as f:
        f.write("%s  %s\n" % (sha, fname))
    print("\nBUILD OK: %s" % out_apk)
    print("Size: %d bytes" % os.path.getsize(out_apk))
    print("SHA-256: %s" % sha)


if __name__ == "__main__":
    main()
