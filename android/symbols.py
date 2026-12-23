# -*- coding: utf-8 -*-
"""核对 APK：pygame 用到的每个符号，在手机上都有人提供吗？

    python android/symbols.py dist/ArrowExodus.apk <NDK 目录>

缺一个符号，游戏就会一打开就闪退，而编译和打包都不会报错。模拟器只能跑 x86_64，
手机却是 arm64，所以三种架构都在这里静态核对一遍。
"""
import glob
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile

TRIPLE = {"arm64-v8a": "aarch64-linux-android", "armeabi-v7a": "arm-linux-androideabi",
          "x86_64": "x86_64-linux-android", "x86": "i686-linux-android"}


def symbols(nm, path):
    """(提供的, 缺了就加载不了的)"""
    out = subprocess.run([nm, "-D", path], capture_output=True, text=True).stdout
    have, need = set(), set()
    for line in out.splitlines():
        p = line.split()
        if len(p) < 2:
            continue
        name = p[-1].split("@")[0]
        if p[-2] == "U":
            need.add(name)
        elif p[-2] not in "wv":
            have.add(name)
    return have, need


def main(apk, ndk):
    nm = os.environ.get("NM") or os.path.join(
        ndk, "toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm")
    sysroot = os.path.join(ndk, "toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib")
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(apk).extractall(tmp)
        for abi in sorted(os.listdir(os.path.join(tmp, "lib"))):
            root = os.path.join(tmp, "lib", abi)
            # libpybundle.so 其实是个 tar.gz。里面的目录没有 x 权限，整包解开会进不去，
            # 所以只把要查的文件单独读出来
            bundle = os.path.join(root, "libpybundle.so")
            mods = []
            with tarfile.open(bundle) as tar:
                for m in tar:
                    if m.isfile() and "/pygame/" in m.name and m.name.endswith(".so"):
                        mods.append(os.path.join(tmp, "%s-%d-%s" % (
                            abi, len(mods), os.path.basename(m.name))))
                        with open(mods[-1], "wb") as f:
                            f.write(tar.extractfile(m).read())
            os.remove(bundle)
            shared = glob.glob(root + "/*.so") + glob.glob(
                os.path.join(sysroot, TRIPLE[abi], "21", "*.so"))
            have = set().union(*(symbols(nm, p)[0] for p in shared))
            miss = {}
            for p in mods:
                own, need = symbols(nm, p)
                if need - have - own:
                    miss[os.path.basename(p)] = sorted(need - have - own)
            print("%-12s pygame 模块 %d 个，系统与自带库符号 %d 个，缺 %d 个" % (
                abi, len(mods), len(have), sum(map(len, miss.values()))))
            for k, v in miss.items():
                print("   !!", k, " ".join(v[:12]))
            bad += bool(miss) or len(mods) < 20 or len(have) < 1000
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:3]) else 0)
