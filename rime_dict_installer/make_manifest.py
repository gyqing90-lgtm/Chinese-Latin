#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成词库增量更新的版本清单 manifest.json。

用法：
  python3 make_manifest.py                    # 版本号默认取当天日期
  python3 make_manifest.py --version 20261210 --note "补充词库"
  python3 make_manifest.py --check            # 只校验，不写文件

发布新词库的标准流程：
  1. 把新版 6 个配置文件放到 resources/dict/config/
  2. 把新版 14 个预编译词库放到 resources/dict/build/
  3. python3 make_manifest.py --version <新版本> --note "<更新说明>"
  4. 重打包两个 zip（含新版词库）后 python3 upload_oss.py && python3 upload_github.py
"""
import argparse
import datetime
import hashlib
import json
import os
import sys
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
DICT = os.path.join(BASE, "resources", "dict")
SUBDIRS = {"config": "Rime 用户目录根目录", "build": "Rime 用户目录/build/"}
MANIFEST = os.path.join(BASE, "manifest.json")

OSS_BASE = "https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/"
GH_BASE = "https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(version, note):
    files = {}
    for sub, dest in SUBDIRS.items():
        folder = os.path.join(DICT, sub)
        if not os.path.isdir(folder):
            sys.exit("缺少目录：" + folder)
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            asset = f"dict-{sub}-{name}"
            files[name] = {
                "target": sub,
                "dest": dest,
                # build 组是 Windows 小狼毫预编译产物，macOS 鼠须管会自行编译，无需下载
                "platform": "windows" if sub == "build" else "all",
                "sha256": sha256_file(path),
                "size": os.path.getsize(path),
                "urls": [
                    OSS_BASE + f"dict/{sub}/{name}",
                    GH_BASE + urllib.parse.quote(asset),
                ],
            }
    if "species.dict.yaml" not in files:
        sys.exit("resources/dict/config/ 下找不到 species.dict.yaml")
    return {
        "version": version,
        "released": datetime.date.today().isoformat(),
        "note": note,
        "manifest_urls": [OSS_BASE + "manifest.json", GH_BASE + "manifest.json"],
        "files": files,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=datetime.date.today().strftime("%Y%m%d"))
    ap.add_argument("--note", default="词库更新")
    ap.add_argument("--check", action="store_true", help="只校验，不写 manifest.json")
    args = ap.parse_args()

    m = build_manifest(args.version, args.note)
    total = sum(v["size"] for v in m["files"].values())
    print(f"版本 {m['version']}  {m['released']}  {m['note']}")
    print(f"文件 {len(m['files'])} 个，合计 {total/1024/1024:.1f} MB")
    for name, v in m["files"].items():
        print(f"  [{v['target']:6s}] {name:34s} {v['size']/1024:9.1f} KB  {v['sha256'][:12]}")

    if args.check:
        print("\n校验通过（未写文件）")
        return 0
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
    print(f"\n已写入 {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
