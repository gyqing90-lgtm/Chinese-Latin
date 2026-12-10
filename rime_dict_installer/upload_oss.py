#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把最新版物种名输入法安装包上传到阿里云 OSS（复用 ~/.tagden/oss.config.json）。

只保留两个最终完整包 + 文档；同时清理旧版增量/自动更新遗留对象。

用法：
  python3 upload_oss.py --dry-run      # 只列计划
  python3 upload_oss.py                # 上传 + 清理旧对象
"""
import argparse
import hashlib
import json
import os
import sys
import time

import oss2

BASE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(BASE, "交付包")
CONFIG_CANDIDATES = [
    os.path.expanduser("~/.tagden/oss.config.json"),
    os.path.expanduser("~/OneDrive/凭证备份/oss.config.json"),
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "oss.config.json"),
]
PREFIX = "rime-species-dict/"

# 最终交付：两个完整安装包 + 文档
FILES = [
    ("物种名输入法_一键安装版_20261210.zip", "Rime-species-dict-installer-Windows.zip"),
    ("Rime物种词库安装器-macOS.zip", "Rime-species-dict-installer-macOS.zip"),
    ("分发说明.md", "README.md"),
    ("更新说明.txt", "更新说明.txt"),
]

# 旧版遗留：旧 exe / 旧源码包 / 旧自动更新 zip（全部删除）
OBSOLETE_EXACT = [
    "Rime-species-dict-installer-Windows.exe",
    "Rime-species-dict-source-and-resources.zip",
    "Rime-species-dict-autoupdate.zip",
    "installer.py",
    "build_windows.bat",
]


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_cfg():
    path = next((p for p in CONFIG_CANDIDATES if os.path.isfile(p)), None)
    if not path:
        sys.exit("找不到 OSS 配置，已尝试：" + "、".join(CONFIG_CANDIDATES))
    print(f"使用 OSS 配置：{path}")
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    for k in ("bucket", "region", "akId", "akSecret"):
        if not cfg.get(k):
            sys.exit(f"OSS 配置缺少 {k}")
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = load_cfg()
    region = cfg["region"] if cfg["region"].startswith("oss-") else "oss-" + cfg["region"]
    endpoint = cfg.get("endpoint") or f"https://{region}.aliyuncs.com"
    print(f"Bucket : {cfg['bucket']}\nEndpoint: {endpoint}\n")

    if args.dry_run:
        print("=== 上传 ===")
        for local, remote in FILES:
            p = os.path.join(DIST, local)
            if not os.path.isfile(p):
                print(f"  [缺失] {local}")
                continue
            print(f"  {local:44s} -> {PREFIX}{remote}  ({os.path.getsize(p)/1024/1024:.1f} MB)")
        print("\n=== 增量更新资源 ===")
        mf = os.path.join(BASE, "manifest.json")
        print(f"  manifest.json -> {PREFIX}manifest.json" if os.path.isfile(mf) else "  [缺失] manifest.json")
        for sub in ("config", "build"):
            folder = os.path.join(BASE, "resources", "dict", sub)
            if os.path.isdir(folder):
                for name in sorted(os.listdir(folder)):
                    p = os.path.join(folder, name)
                    if os.path.isfile(p):
                        print(f"  dict/{sub}/{name}  ({os.path.getsize(p)/1024/1024:.1f} MB)")
        print("\n=== 删除旧对象 ===")
        for k in OBSOLETE_EXACT:
            print(f"  {PREFIX}{k}")
        return 0

    auth = oss2.Auth(cfg["akId"], cfg["akSecret"])
    bucket = oss2.Bucket(auth, endpoint, cfg["bucket"])

    def put(src, key, label):
        if not os.path.isfile(src):
            print(f"跳过（本地不存在）：{label}", flush=True)
            return
        size = os.path.getsize(src)
        try:
            meta = bucket.get_object_meta(key)
            if meta.content_length == size and getattr(meta, "etag", "").strip('"') == _md5(src):
                print(f"跳过（远端已是最新）：{label}", flush=True)
                return
        except Exception:
            pass
        print(f"上传 {label} ({size/1024/1024:.1f} MB) -> {key} ...", flush=True)
        t0 = time.time()
        oss2.resumable_upload(
            bucket, key, src,
            multipart_threshold=4 * 1024 * 1024,
            part_size=2 * 1024 * 1024,
            num_threads=2,
            progress_callback=None,
        )
        print(f"  完成，用时 {time.time()-t0:.1f}s", flush=True)

    print("=== 上传最新版 ===", flush=True)
    for local, remote in FILES:
        put(os.path.join(DIST, local), PREFIX + remote, remote)

    # 增量更新资源：manifest 最后上传（确保引用文件已就位）
    print("\n=== 上传增量更新资源 ===", flush=True)
    for sub in ("config", "build"):
        folder = os.path.join(BASE, "resources", "dict", sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            p = os.path.join(folder, name)
            if os.path.isfile(p):
                put(p, PREFIX + f"dict/{sub}/{name}", f"dict/{sub}/{name}")
    put(os.path.join(BASE, "manifest.json"), PREFIX + "manifest.json", "manifest.json")

    print("\n=== 清理旧版对象 ===", flush=True)
    for key in OBSOLETE_EXACT:
        try:
            bucket.delete_object(PREFIX + key)
            print(f"  已删除 {key}", flush=True)
        except Exception as e:
            print(f"  删除失败 {key}: {e}", flush=True)

    host = endpoint.replace("https://", "").replace("http://", "")
    base = f"https://{cfg['bucket']}.{host}/{PREFIX}"
    print("\n最终下载地址：")
    for _, remote in FILES:
        print(f"  {base}{remote}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
