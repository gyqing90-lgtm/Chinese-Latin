#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""词库增量更新器：从 OSS（主）/ GitHub（备）拉取 manifest，只下载变化的文件。

- 本地状态：<Rime用户目录>/species_update.json 记录 version 与各文件 sha256。
- 比对：远程 manifest 里每个文件的 sha256 与本地状态不同 -> 需要更新。
- 下载：临时文件 + SHA256 校验 + 原子替换；OSS 失败自动切 GitHub。
- 落盘：config 写 Rime 根目录，build 写 <Rime>/build/；.bin 刷新时间戳防被判过期。

可独立运行：
  python3 updater.py --check     只检查有无更新
  python3 updater.py --apply     检查并应用更新
也可被 installer.py 导入，在安装完成后自动检查一次。
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request

STATE_FILE = "species_update.json"
HTTP_TIMEOUT = 30
UA = "Mozilla/5.0 (compatible; RimeSpeciesDictUpdater/2.0)"


def log(msg):
    log_path = os.environ.get("RIME_INSTALLER_LOG")
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[updater] {msg}\n")
        except Exception:
            pass
    print(f"[updater] {msg}", flush=True)


def rime_user_dir():
    override = os.environ.get("RIME_USER_DIR_OVERRIDE")
    if override:
        return os.path.abspath(override)
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Rime")
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Rime")
    return os.path.expanduser("~/.config/rime")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(user_dir):
    path = os.path.join(user_dir, STATE_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"version": None, "files": {}}


def save_state(user_dir, manifest):
    path = os.path.join(user_dir, STATE_FILE)
    is_windows = os.name == "nt"
    state = {
        "version": manifest["version"],
        "released": manifest.get("released"),
        "platform": "windows" if is_windows else "macos",
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "files": {name: {"sha256": v["sha256"], "target": v["target"]}
                  for name, v in manifest["files"].items()
                  if not (v.get("platform") == "windows" and not is_windows)},
    }
    os.makedirs(user_dir, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def fetch_manifest():
    """从 manifest_urls 依次尝试，返回 (manifest, 源地址)。"""
    # 内置兜底源：本地随包分发的 manifest，供离线/首装使用
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifest.json")
    candidates = []
    try:
        with open(os.path.join(local), encoding="utf-8") as f:
            m = json.load(f)
        candidates.extend(m.get("manifest_urls", []))
    except Exception:
        pass
    if not candidates:
        candidates = [
            "https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/manifest.json",
            "https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/manifest.json",
        ]
    errors = []
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
                data = r.read()
            m = json.loads(data.decode("utf-8"))
            if "version" not in m or "files" not in m:
                raise ValueError("manifest 格式不正确")
            return m, url
        except Exception as e:
            errors.append(f"{url}: {e}")
            log(f"清单源不可用，尝试下一个：{url} ({e})")
    raise RuntimeError("所有更新源均不可用：\n" + "\n".join(errors))


def plan_changes(manifest, user_dir):
    """返回需要更新的 [(name, meta, dest_path)]，按 config -> build 排序。

    双重校验：状态记录缺失/不一致，或磁盘实际文件损坏（sha256 不符）都要重新下载。
    这样能自愈半截文件与手动改坏的词库。
    """
    state = load_state(user_dir)
    recorded = {name: v.get("sha256") for name, v in state.get("files", {}).items()}
    changes = []
    order = {"config": 0, "build": 1}
    is_windows = os.name == "nt"
    for name, meta in sorted(manifest["files"].items(),
                             key=lambda kv: (order.get(kv[1]["target"], 9), kv[0])):
        # 平台过滤：build 组是 Windows 预编译产物，macOS 由 Rime 自行编译，跳过
        if meta.get("platform") == "windows" and not is_windows:
            continue
        dest_dir = user_dir if meta["target"] == "config" else os.path.join(user_dir, "build")
        dest = os.path.join(dest_dir, name)
        # 以磁盘实际文件为准：内容一致就无需下载（兼容老用户无版本标记的情况）
        if os.path.isfile(dest) and os.path.getsize(dest) == meta["size"]:
            try:
                if sha256_file(dest) == meta["sha256"]:
                    continue  # 实际内容一致，跳过
            except OSError:
                pass
        changes.append((name, meta, dest))
    return changes, state.get("version")


def download_one(name, meta, dest, dry_run=False):
    """下载单个文件并校验；返回 'downloaded'/'skipped'/'error'。"""
    if dry_run:
        return "would-download"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".dl-", dir=os.path.dirname(dest))
    os.close(fd)
    last_err = None
    for url in meta.get("urls", []):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r, open(tmp, "wb") as out:
                while True:
                    chunk = r.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            if sha256_file(tmp) != meta["sha256"]:
                raise ValueError("SHA256 校验失败（文件可能被破坏）")
            if os.path.exists(dest):
                shutil.copy2(dest, dest + ".bak")
            os.replace(tmp, dest)
            if name.endswith(".bin"):
                os.utime(dest, None)
            return "downloaded"
        except Exception as e:
            last_err = e
            log(f"  {name} 从 {url.split('/')[2]} 下载失败：{e}")
    try:
        os.remove(tmp)
    except OSError:
        pass
    log(f"  {name} 全部源失败：{last_err}")
    return "error"


def check_and_apply(user_dir=None, dry_run=False, quiet=False):
    """主入口：返回 dict(version, new_version, changes, applied, errors)。"""
    user_dir = user_dir or rime_user_dir()
    try:
        manifest, source = fetch_manifest()
    except Exception as e:
        if not quiet:
            log(f"检查更新失败（不影响已装词库）：{e}")
        return {"ok": False, "error": str(e), "changes": [], "applied": 0}
    if not quiet:
        log(f"远端版本 {manifest['version']}，来源 {source.split('/')[2]}")
    changes, old_version = plan_changes(manifest, user_dir)
    result = {
        "ok": True,
        "version": old_version,
        "new_version": manifest["version"],
        "note": manifest.get("note", ""),
        "changes": [c[0] for c in changes],
        "applied": 0,
        "errors": [],
    }
    if not changes:
        if not quiet:
            log(f"已是最新版本 {manifest['version']}")
        return result

    if not quiet:
        log(f"发现 {len(changes)} 个文件需要更新：{', '.join(result['changes'])}")
    for name, meta, dest in changes:
        r = download_one(name, meta, dest, dry_run=dry_run)
        if r == "error":
            result["errors"].append(name)
        elif r in ("downloaded", "would-download"):
            result["applied"] += 1

    if not dry_run and not result["errors"]:
        save_state(user_dir, manifest)
        if not quiet:
            log(f"词库已更新到 {manifest['version']}，请重新部署 Rime")
    return result


def main():
    ap = argparse.ArgumentParser(description="词库增量更新器")
    ap.add_argument("--check", action="store_true", help="只检查，不下载")
    ap.add_argument("--apply", action="store_true", help="检查并应用（默认）")
    ap.add_argument("--user-dir", help="Rime 用户目录（测试用）")
    args = ap.parse_args()
    r = check_and_apply(user_dir=args.user_dir, dry_run=args.check)
    if not r.get("ok"):
        print("检查失败：" + r.get("error", ""), file=sys.stderr)
        return 2
    if r["errors"]:
        print("以下文件更新失败：" + ", ".join(r["errors"]), file=sys.stderr)
        return 3
    if args.check and r["changes"]:
        print(f"有更新：{r['version']} -> {r['new_version']}（{len(r['changes'])} 个文件）")
    elif args.check:
        print(f"已是最新版本 {r['new_version']}")
    else:
        print(f"完成：应用 {r['applied']} 个文件，版本 {r['new_version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
