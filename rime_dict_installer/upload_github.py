#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把最新版物种名输入法安装包上传到 GitHub 仓库 gyqing90-lgtm/Chinese-Latin。

- 两个最新完整 zip 作为 Release 附件
- README 与说明文档提交到仓库
- 同时清理旧版增量/自动更新遗留的附件与仓库文件

凭据从 macOS 钥匙串 / git credential store 读取，可用 GITHUB_TOKEN 覆盖。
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
RELEASE_NAME = "Rime 物种名输入法 v1.0.0（20261210 · 154 万条）"

BASE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(BASE, "交付包")

# 仓库里保留的说明文件与更新器脚本
SMALL_FILES = [
    ("分发说明.md", "rime_dict_installer/分发说明.md"),
    ("更新说明.txt", "rime_dict_installer/更新说明.txt"),
    ("auto_update.ps1", "rime_dict_installer/auto_update.ps1"),
    ("setup_autoupdate.ps1", "rime_dict_installer/setup_autoupdate.ps1"),
    ("auto_update_macos.sh", "rime_dict_installer/auto_update_macos.sh"),
    ("com.rime.species.autoupdate.plist", "rime_dict_installer/com.rime.species.autoupdate.plist"),
    ("installer.py", "rime_dict_installer/installer.py"),
    ("updater.py", "rime_dict_installer/updater.py"),
    ("make_manifest.py", "rime_dict_installer/make_manifest.py"),
    ("upload_oss.py", "rime_dict_installer/upload_oss.py"),
    ("upload_github.py", "rime_dict_installer/upload_github.py"),
]

# Release 两个最新完整包
BIG_FILES = [
    ("物种名输入法_一键安装版_20261210.zip", "Rime-species-dict-installer-Windows.zip"),
    ("Rime物种词库安装器-macOS.zip", "Rime-species-dict-installer-macOS.zip"),
]

# 仓库里要删除的旧版遗留
OBSOLETE_REPO_FILES = [
    "rime_dict_installer/build_windows.bat",
]
# Release 附件保留名单：两个包 + manifest + 20 个词库文件
KEEP_ASSETS = {remote for _, remote in BIG_FILES} | {"manifest.json"}
for _sub in ("config", "build"):
    _folder = os.path.join(BASE, "resources", "dict", _sub)
    if os.path.isdir(_folder):
        for _n in os.listdir(_folder):
            KEEP_ASSETS.add(f"dict-{_sub}-{_n}")


def token_from_credential_file(path):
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


def delete_repo_file(token, path):
    if not repo_file_exists(token, path):
        return
    url = f"https://api.github.com/repos/{REPO}/contents/{enc_path(path)}"
    _, info = api("GET", url + f"?ref={BRANCH}", token)
    api("DELETE", url, token, {
        "message": f"Remove legacy updater file {path}",
        "sha": info["sha"],
        "branch": BRANCH,
    })
    print(f"  已删除仓库文件 {path}")


def put_file(token, local, remote, source_dir=None):
    src = os.path.join(source_dir or DIST, local)
    if not os.path.isfile(src):
        print(f"  跳过（本地不存在）：{local}")
        return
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
    gh_release = f"https://github.com/{REPO}/releases/download/{TAG}/"
    return "\n".join([
        "# 物种名输入法（Rime / 小狼毫 · 鼠须管）",
        "",
        "把 **154 万条**「中文名 拉丁名」词条装进 Rime 输入法。输入中文拼音首字母即可出词，",
        "例如 `cfd` → `菜粉蝶 Pieris rapae`、`qcm` → `鞘翅目 Coleoptera`。",
        "界/门/纲/目/科/属等高阶元排在种名之前，异名用 `->` 标注。",
        "",
        "## 下载",
        "",
        "| 系统 | 文件 | 说明 |",
        "|---|---|---|",
        f"| **Windows** | [一键安装版]({gh_release}Rime-species-dict-installer-Windows.zip)（[OSS 镜像]({oss_base}Rime-species-dict-installer-Windows.zip)） | 解压后双击 `一键安装.bat`，约 1 分钟装好 |",
        f"| **macOS** | [macOS 安装包]({gh_release}Rime-species-dict-installer-macOS.zip)（[OSS 镜像]({oss_base}Rime-species-dict-installer-macOS.zip)） | 解压后双击 app 安装 |",
        "",
        "两个包都内置最新版 154 万条词库，装好即用。",
        "",
        "## 后台自动更新（用户零操作）",
        "",
        "安装一次后，系统会在**登录时 + 每小时**静默检查词库版本，词库一更新就自动下载生效——不用双击、不用重装、无弹窗。两个平台都支持：",
        "",
        "- **Windows**：计划任务 `RimeSpeciesDictAutoUpdate`，日志 `%APPDATA%\\Rime\\auto_update.log`。",
        "- **macOS**：launchd 任务 `com.rime.species.autoupdate`，日志 `~/Library/Rime/auto_update.log`。",
        "",
        "只下载变化的文件，校验 SHA256（坏了自动重下）；OSS 主源，失败自动切 GitHub。详见 [更新说明.txt](../../blob/main/rime_dict_installer/更新说明.txt)。",
        "",
        "### 开发者：发布新词库",
        "",
        "1. 替换 `resources/dict/config/`（配置）与 `resources/dict/build/`（预编译 bin）。",
        "2. `python3 make_manifest.py --version <新版本> --note \"<说明>\"`。",
        "3. 重打包两个 zip（含新版词库）后 `python3 upload_oss.py && python3 upload_github.py`。",
        "用户端无需重装，后台任务自动拉取。版本清单：[manifest.json](../../blob/main/rime_dict_installer/manifest.json)。",
        "",
        "## 用法",
        "",
        "安装后默认方案即「物种名」，直接敲首字母出词；也支持全拼、普通中文输入。",
        "详见 [分发说明.md](分发说明.md)。",
        "",
    ])


def put_readme(token):
    path = "rime_dict_installer/README.md"
    content = base64.b64encode(readme_text().encode("utf-8")).decode("ascii")
    data = {
        "message": "Update README for Rime species dictionary installer",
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
        "body": "物种名输入法 20261210 版：154 万条中文名-拉丁名词条。\n\nWindows 一键安装版 zip + macOS 安装包 zip。",
        "draft": False,
        "prerelease": False,
    }
    _, rel = api("POST", f"https://api.github.com/repos/{REPO}/releases", token, data)
    print(f"  已创建 Release {TAG}")
    return rel


def upload_asset(token, rel, local, remote, absolute=False):
    src = local if absolute else os.path.join(DIST, local)
    if not os.path.isfile(src):
        print(f"  跳过（本地不存在）：{local}")
        return
    size = os.path.getsize(src)
    existing = next((a for a in rel.get("assets", []) if a["name"] == remote), None)
    if existing and existing.get("size") == size:
        print(f"  跳过（远端已是最新）：{remote} ({size/1024/1024:.1f} MB)")
        return
    if existing:
        api("DELETE", existing["url"], token)
        print(f"  删除旧附件 {remote}")
    _, rel = api("GET", f"https://api.github.com/repos/{REPO}/releases/tags/{TAG}", token)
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

    print("[1/4] 清理仓库旧版遗留")
    for path in OBSOLETE_REPO_FILES:
        delete_repo_file(token, path)

    print("\n[2/4] 提交说明文档、更新器与 README")
    for local, remote in SMALL_FILES:
        put_file(token, local, remote, source_dir=BASE)
    if os.path.isfile(os.path.join(BASE, "manifest.json")):
        put_file(token, "manifest.json", "rime_dict_installer/manifest.json", source_dir=BASE)
    put_readme(token)

    print("\n[3/4] 准备 Release 并清理旧附件")
    rel = ensure_release(token)
    for a in rel.get("assets", []):
        if a["name"] not in KEEP_ASSETS:
            api("DELETE", a["url"], token)
            print(f"  已删除旧附件 {a['name']}")

    print("\n[4/4] 上传两个完整包 + 增量词库资源")
    for local, remote in BIG_FILES:
        upload_asset(token, rel, local, remote)
    count = 0
    for sub in ("config", "build"):
        folder = os.path.join(BASE, "resources", "dict", sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            src = os.path.join(folder, name)
            if os.path.isfile(src):
                upload_asset(token, rel, src, f"dict-{sub}-{name}", absolute=True)
                count += 1
    if os.path.isfile(os.path.join(BASE, "manifest.json")):
        upload_asset(token, rel, os.path.join(BASE, "manifest.json"), "manifest.json", absolute=True)
    print(f"  增量资源 {count} 个 + manifest 已上传")

    print(f"\n完成：https://github.com/{REPO}/releases/tag/{TAG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
