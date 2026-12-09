#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 Rime 词库安装包上传到阿里云 OSS（复用 ~/.tagden/oss.config.json 凭据）。

用法：
  python3 upload_oss.py --dry-run      # 只列计划
  python3 upload_oss.py                # 实际上传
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
DICT_DIR = os.path.join(BASE, "resources", "dict")
CONFIG_CANDIDATES = [
    os.path.expanduser("~/.tagden/oss.config.json"),
    os.path.expanduser("~/OneDrive/凭证备份/oss.config.json"),
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "oss.config.json"),
]
PREFIX = "rime-species-dict/"   # OSS 上的目录前缀，与 tagden/ 等隔离

FILES = [
    ("物种名输入法_一键安装_自动更新版.zip", "Rime-species-dict-autoupdate.zip"),
    ("更新说明.txt", "更新说明.txt"),
    ("RimeSpeciesDictInstaller.exe", "Rime-species-dict-installer-Windows.exe"),
    ("Rime物种词库安装器-macOS.zip", "Rime-species-dict-installer-macOS.zip"),
    ("Rime词库安装器-源码与资源.zip", "Rime-species-dict-source-and-resources.zip"),
    ("installer.py", "installer.py"),
    ("build_windows.bat", "build_windows.bat"),
    ("分发说明.md", "README.md"),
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
    print(f"Bucket : {cfg['bucket']}")
    print(f"Region : {region}")
    print(f"Prefix : {PREFIX}")
    print(f"Endpoint: {endpoint}\n")

    # 增量更新资源：manifest + 19 个词库文件（config/build）
    update_files = []
    manifest_path = os.path.join(BASE, "manifest.json")
    if os.path.isfile(manifest_path):
        update_files.append((manifest_path, "manifest.json"))
    for sub in ("config", "build"):
        folder = os.path.join(DICT_DIR, sub)
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                p = os.path.join(folder, name)
                if os.path.isfile(p):
                    update_files.append((p, f"dict/{sub}/{name}"))

    if args.dry_run:
        for local, remote in FILES:
            p = os.path.join(DIST, local)
            if not os.path.isfile(p):
                continue
            print(f"  {local:44s} -> oss://{cfg['bucket']}/{PREFIX}{remote}"
                  f"  ({os.path.getsize(p)/1024/1024:.1f} MB)")
        print(f"\n  --- 增量更新资源 {len(update_files)} 个 ---")
        for p, remote in update_files:
            print(f"  {os.path.basename(p):44s} -> oss://{cfg['bucket']}/{PREFIX}{remote}"
                  f"  ({os.path.getsize(p)/1024/1024:.1f} MB)")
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
            # 大小一致时再比对 MD5，避免同大小的旧文件被误跳过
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

    for local, remote in FILES:
        src = os.path.join(DIST, local)
        if not os.path.isfile(src):
            print(f"跳过（本地不存在，由 GitHub Actions 单独上传）：{local}", flush=True)
            continue
        key = PREFIX + remote
        size = os.path.getsize(src)
        try:
            meta = bucket.get_object_meta(key)
            if meta.content_length == size:
                print(f"跳过（远端已存在且大小一致）：{remote}", flush=True)
                continue
        except Exception:
            pass  # 对象不存在或检查失败，正常上传
        print(f"上传 {local} ({size/1024/1024:.1f} MB) -> {key} ...", flush=True)
        t0 = time.time()
        # 单请求 PUT 大文件在沙箱代理下会连接重置，改用分片上传
        oss2.resumable_upload(
            bucket, key, src,
            multipart_threshold=4 * 1024 * 1024,
            part_size=2 * 1024 * 1024,
            num_threads=2,
            progress_callback=None,
        )
        print(f"  完成，用时 {time.time()-t0:.1f}s", flush=True)

    # 增量更新资源最后上传（manifest 最后，确保引用文件已就位）
    print(f"\n--- 上传增量更新资源 {len(update_files)} 个 ---", flush=True)
    for src, remote in update_files:
        put(src, PREFIX + remote, remote)

    host = endpoint.replace("https://", "").replace("http://", "")
    base = f"https://{cfg['bucket']}.{host}/{PREFIX}"
    print("\n上传完成。公开访问地址（需 bucket 或 object 为 public-read）：")
    for _, remote in FILES:
        print(f"  {base}{remote}")
    print(f"  {base}manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
