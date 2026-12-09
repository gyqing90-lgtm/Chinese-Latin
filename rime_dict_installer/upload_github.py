#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 Rime 词库安装包上传到 GitHub 仓库 gyqing90-lgtm/Chinese-Latin。

- 小文件（源码/说明/README）直接提交到仓库 rime_dict_installer/ 目录
- 大文件（zip）作为 Release 附件上传，避免仓库膨胀

凭据从 macOS 钥匙串 github.com 条目读取，可用 GITHUB_TOKEN 覆盖。
"""

import base64
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
import urllib.error

REPO = "gyqing90-lgtm/Chinese-Latin"
BRANCH = "main"
TAG = "rime-dict-v1.0.0"
RELEASE_NAME = "Rime 物种名词库安装器 v1.0.0"

BASE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(BASE, "交付包")
DICT_DIR = os.path.join(BASE, "resources", "dict")

SMALL_FILES = [
    ("installer.py", "rime_dict_installer/installer.py"),
    ("updater.py", "rime_dict_installer/updater.py"),
    ("make_manifest.py", "rime_dict_installer/make_manifest.py"),
    ("build_windows.bat", "rime_dict_installer/build_windows.bat"),
    ("upload_oss.py", "rime_dict_installer/upload_oss.py"),
    ("upload_github.py", "rime_dict_installer/upload_github.py"),
    ("分发说明.md", "rime_dict_installer/分发说明.md"),
]
BIG_FILES = [
    ("RimeSpeciesDictInstaller.exe", "Rime-species-dict-installer-Windows.exe"),
    ("Rime物种词库安装器-macOS.zip", "Rime-species-dict-installer-macOS.zip"),
    ("Rime词库安装器-源码与资源.zip", "Rime-species-dict-source-and-resources.zip"),
]


def token_from_credential_file(path):
    """从 git credential store 文件中读取 github.com 的 token（不回显）。"""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "github.com" not in line or "://" not in line:
                continue
            try:
                token = urllib.parse.urlsplit(line).password
                if token:
                    return token
            except Exception:
                continue
    return None


def get_token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    for path in (
        os.path.expanduser("~/.git-credentials"),
        os.path.expanduser("~/OneDrive/凭证备份/github.git-credentials"),
    ):
        token = token_from_credential_file(path)
        if token:
            print(f"使用 GitHub 凭据：{path}")
            return token
    try:
        out = subprocess.run(
            ["security", "find-internet-password", "-s", "github.com", "-w"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip()
    except Exception as e:
        sys.exit(f"无法读取 GitHub token：{e}\n请设置 GITHUB_TOKEN 环境变量。")


def enc_path(path):
    """对 URL 路径中的非 ASCII 字符做百分号编码（保留 /）。"""
    return "/".join(urllib.parse.quote(seg) for seg in path.split("/"))


def api(method, url, token, data=None, extra_headers=None):
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "rime-dict-uploader",
    }
    if extra_headers:
        headers.update(extra_headers)
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read().decode("utf-8")
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", "replace")
        if not (method == "GET" and e.code == 404):
            print(f"  HTTP {e.code} {method} {url}\n  {err[:500]}", file=sys.stderr)
        raise


def repo_file_exists(token, path):
    url = f"https://api.github.com/repos/{REPO}/contents/{enc_path(path)}?ref={BRANCH}"
    try:
        api("GET", url, token)
        return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise


def put_file(token, local, remote, source_dir=None):
    src = os.path.join(source_dir or DIST, local)
    with open(src, "rb") as f:
        content = base64.b64encode(f.read()).decode("ascii")
    data = {
        "message": f"Add {remote} (Rime species dictionary installer)",
        "content": content,
        "branch": BRANCH,
    }
    if repo_file_exists(token, remote):
        url = f"https://api.github.com/repos/{REPO}/contents/{enc_path(remote)}"
        _, info = api("GET", url + f"?ref={BRANCH}", token)
        data["sha"] = info["sha"]
        data["message"] = f"Update {remote} (Rime species dictionary installer)"
    url = f"https://api.github.com/repos/{REPO}/contents/{enc_path(remote)}"
    api("PUT", url, token, data)
    print(f"  已提交 {remote}")


def readme_text():
    oss_base = "https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/"
    lines = [
        "# 物种名输入法（Rime / 小狼毫 · 鼠须管）",
        "",
        "把 **73.5 万条**「中文名 拉丁名」词条装进 Rime 输入法。输入中文拼音首字母即可出词，",
        "例如 `cfd` → `菜粉蝶 Pieris rapae`、`qcm` → `鞘翅目 Coleoptera`。",
        "界/门/纲/目/科/属等高阶元排在种名之前，异名用 `->` 标注。",
        "",
        "## 下载",
        "",
        "| 系统 | 文件 |",
        "|---|---|",
        f"| Windows | [Windows 安装包 exe]({oss_base}Rime-species-dict-installer-Windows.exe)（双击即可运行） |",
        f"| macOS | [macOS 安装包]({oss_base}Rime-species-dict-installer-macOS.zip) |",
        f"| Windows（源码） | [源码与资源包]({oss_base}Rime-species-dict-source-and-resources.zip)（双击 `build_windows.bat` 可自行生成 exe） |",
        "",
        "也可从本仓库 [Releases](../../releases/tag/rime-dict-v1.0.0) 下载附件：",
        "`Rime-species-dict-installer-Windows.exe`（Windows 安装包）、",
        "`Rime-species-dict-installer-macOS.zip`（macOS 安装包）、",
        "`Rime-species-dict-source-and-resources.zip`（Windows 打包用源码与资源）。",
        "",
        "## 词库增量更新（不用重装软件）",
        "",
        "词库与安装器分离托管。以后词库更新时，重新双击**同一个安装器**即可：",
        "它会自动比对本地版本，只下载变化的文件（OSS 主源，失败自动切 GitHub），"
        "下载后校验 SHA256 并提示重新部署。",
        "",
        "- 手动检查：命令行运行 `installer.py --check-update`（只看不下载）或 `--apply-update`（检查并安装）。",
        "- 独立更新器：`python3 updater.py --check / --apply`。",
        "- 版本清单：[manifest.json](../../blob/main/rime_dict_installer/manifest.json)，"
        f"含每个文件的 SHA256 与下载源；OSS 地址 {oss_base}manifest.json。",
        "",
        "## 用法",
        "",
        "安装后默认方案即「物种名」，直接敲首字母出词；也支持全拼、普通中文输入。",
        "详见 [分发说明.md](分发说明.md)。",
        "",
        "## 目录说明",
        "",
        "- `installer.py` — 跨平台安装器源码（部署独立 species 方案 + 自动增量更新）",
        "- `updater.py` — 增量更新核心（OSS/GitHub 双源、SHA256 校验、原子替换）",
        "- `make_manifest.py` — 发布新词库时生成版本清单",
        "- `manifest.json` — 当前词库版本与文件校验和",
        "- `build_windows.bat` — Windows 一键打包脚本",
        "- `分发说明.md` — 给朋友的使用说明",
        "",
    ]
    return "\n".join(lines)


def put_readme(token):
    path = "rime_dict_installer/README.md"
    content = base64.b64encode(readme_text().encode("utf-8")).decode("ascii")
    data = {
        "message": "Add README for Rime species dictionary installer",
        "content": content,
        "branch": BRANCH,
    }
    if repo_file_exists(token, path):
        url = f"https://api.github.com/repos/{REPO}/contents/{enc_path(path)}"
        _, info = api("GET", url + f"?ref={BRANCH}", token)
        data["sha"] = info["sha"]
    api("PUT", f"https://api.github.com/repos/{REPO}/contents/{enc_path(path)}", token, data)
    print(f"  已提交 {path}")


def ensure_release(token):
    url = f"https://api.github.com/repos/{REPO}/releases/tags/{TAG}"
    try:
        _, rel = api("GET", url, token)
        return rel
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    data = {
        "tag_name": TAG,
        "name": RELEASE_NAME,
        "body": "Rime 物种名词库安装器 v1.0.0\n\n含 Windows 可双击 exe、macOS 可双击安装包、Windows 一键打包脚本与全部词库资源。",
        "draft": False,
        "prerelease": False,
    }
    _, rel = api("POST", f"https://api.github.com/repos/{REPO}/releases", token, data)
    print(f"  已创建 Release {TAG}")
    return rel


def upload_asset(token, rel, local, remote, absolute=False):
    src = local if absolute else os.path.join(DIST, local)
    if not os.path.isfile(src):
        print(f"  跳过（本地不存在，由 GitHub Actions 单独上传）：{local}")
        return
    # 先删除同名旧资源，保证可重复运行
    for a in rel.get("assets", []):
        if a["name"] == remote:
            api("DELETE", a["url"], token)
            print(f"  删除旧附件 {remote}")
    size = os.path.getsize(src)
    url = rel["upload_url"].split("{")[0] + f"?name={urllib.parse.quote(remote)}"
    print(f"  上传附件 {remote} ({size/1024/1024:.1f} MB) ...", flush=True)
    with open(src, "rb") as f:
        req = urllib.request.Request(url, data=f.read(), method="POST", headers={
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/zip",
            "User-Agent": "rime-dict-uploader",
        })
        with urllib.request.urlopen(req, timeout=600) as r:
            json.loads(r.read().decode("utf-8"))
    print("  完成")


def main():
    token = get_token()
    print(f"仓库：{REPO} (分支 {BRANCH})\n")

    print("[1/3] 提交源码、清单与说明到仓库")
    for local, remote in SMALL_FILES:
        put_file(token, local, remote)
    if os.path.isfile(os.path.join(BASE, "manifest.json")):
        put_file(token, "manifest.json", "rime_dict_installer/manifest.json", source_dir=BASE)
    put_readme(token)

    print("\n[2/3] 准备 Release")
    rel = ensure_release(token)

    print("\n[3/3] 上传安装包到 Release")
    for local, remote in BIG_FILES:
        upload_asset(token, rel, local, remote)

    # 增量更新词库文件：扁平命名 dict-{config|build}-{name}，与 manifest 中 urls 一致
    print("\n[4/4] 上传增量更新词库文件（19 个）")
    count = 0
    for sub in ("config", "build"):
        folder = os.path.join(DICT_DIR, sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            src = os.path.join(folder, name)
            if not os.path.isfile(src):
                continue
            asset = f"dict-{sub}-{name}"
            # upload_asset 从 DIST 取文件，这里临时用相对路径技巧：直接传绝对路径支持
            upload_asset(token, rel, src, asset, absolute=True)
            count += 1
    if os.path.isfile(os.path.join(BASE, "manifest.json")):
        upload_asset(token, rel, os.path.join(BASE, "manifest.json"), "manifest.json", absolute=True)
    print(f"  增量资源 {count} 个 + manifest 已上传")

    print(f"\n完成：https://github.com/{REPO}/releases/tag/{TAG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
