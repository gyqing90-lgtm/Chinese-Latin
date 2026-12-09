#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""物种名输入法安装器（macOS / Windows 共用核心）。

新架构：独立的「物种名」Rime 方案（species.schema.yaml + species.dict.yaml），
而非挂载到 luna_pinyin。候选格式「中文名 拉丁名」。

行为：
1. 检测是否已安装 Rime 输入法（鼠须管 / 小狼毫）。
2. 未安装 -> 弹窗提示运行安装包内自带的输入法安装程序，并打开其所在文件夹。
3. 已安装 -> 复制方案文件（词库/schema/lua/简体词库），幂等合并方案列表，
   把「物种名」放到首位，不丢失用户已有方案。
"""

import glob
import os
import shutil
import subprocess
import sys
import webbrowser

DICT = "species"
# 方案所需的文件（源目录 resources/rime/ 下）
SCHEME_FILES = [
    "species.schema.yaml",
    "species.dict.yaml",
    "rime.lua",
    "luna_pinyin.dict.yaml",
    "essay.txt",
]
RIME_SITE = "https://rime.im/download/"


def open_folder(path):
    """在文件管理器中打开目录。"""
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif os.name == "nt":
            os.startfile(path)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


# ---------- 基础工具 ----------

def say(title, text, fatal=False):
    """弹窗提示；无图形环境时回退到终端输出。"""
    log_path = os.environ.get("RIME_INSTALLER_LOG")
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[{title}] {text}\n")
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        if fatal:
            messagebox.showerror(title, text)
        else:
            messagebox.showinfo(title, text)
        root.update()
        root.destroy()
    except Exception:
        print(f"[{title}] {text}", flush=True)


def resource_dir():
    """定位包含 resources/ 与 rime_installers/ 的资源根目录。"""
    candidates = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(sys._MEIPASS)
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        contents = os.path.dirname(os.path.dirname(sys.executable))
        candidates.extend([
            os.path.join(contents, "Resources"),
            os.path.join(contents, "Frameworks"),
        ])
    candidates.append(os.path.dirname(os.path.abspath(__file__)))
    for c in candidates:
        if os.path.isfile(os.path.join(c, "resources", "rime", f"{DICT}.dict.yaml")):
            return c
    return candidates[0] if candidates else os.getcwd()


def rime_user_dir():
    override = os.environ.get("RIME_USER_DIR_OVERRIDE")
    if override:
        return os.path.abspath(override)
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Rime")
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Rime")
    return os.path.expanduser("~/.config/rime")


def rime_installed():
    """检测系统里是否已有 Rime 输入法。"""
    if sys.platform == "darwin":
        return (
            os.path.isdir("/Library/Input Methods/Squirrel.app")
            or os.path.isdir(os.path.expanduser("~/Library/Input Methods/Squirrel.app"))
            or os.path.isdir(rime_user_dir())
        )
    if os.name == "nt":
        patterns = [
            r"C:\Program Files (x86)\Rime\weasel-*",
            r"C:\Program Files\Rime\weasel-*",
            r"C:\Program Files (x86)\Rime\weasel",
            r"C:\Program Files\Rime\weasel",
        ]
        if any(glob.glob(p) for p in patterns):
            return True
        return os.path.isdir(rime_user_dir())
    return os.path.isdir(rime_user_dir())


# ---------- 方案列表合并 ----------

def merge_schema_list(path):
    """在 default.custom.yaml 中把 species 放到方案列表首位，保留用户其他方案。

    返回 'created' / 'updated' / 'unchanged'。
    """
    lines_new = [
        "patch:",
        "  schema_list:",
        "    - {schema: species}",
    ]
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines_new) + "\n")
        return "created"

    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()

    # 已有 species 且排首位 -> 不动
    schema_list_idx = next(
        (i for i, line in enumerate(lines) if line.strip() == "schema_list:"), None
    )
    if schema_list_idx is not None:
        # 收集紧随其后的列表项
        items = []
        j = schema_list_idx + 1
        while j < len(lines):
            s = lines[j].strip()
            if s.startswith("- "):
                items.append(j)
                j += 1
            elif s == "":
                j += 1
            else:
                break
        first = lines[items[0]].strip() if items else ""
        if "schema: species" in first:
            return "unchanged"
        # 有列表但 species 不在首位：备份后把 species 插到最前
        shutil.copy2(path, path + ".bak")
        if items:
            lines.insert(items[0], "    - {schema: species}")
        else:
            lines.insert(schema_list_idx + 1, "    - {schema: species}")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        return "updated"

    # 没有 schema_list 键 -> 备份后在 patch 下追加
    shutil.copy2(path, path + ".bak")
    patch_idx = next((i for i, line in enumerate(lines) if line.strip() == "patch:"), None)
    if patch_idx is None:
        lines.append("patch:")
        patch_idx = len(lines) - 1
    lines[patch_idx + 1:patch_idx + 1] = [
        "  schema_list:",
        "    - {schema: species}",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return "updated"


# ---------- 安装 ----------

def copy_if_changed(src, dst):
    if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        shutil.copy2(dst, dst + ".bak")
    shutil.copy2(src, dst)
    return True


def install():
    res = resource_dir()
    rime_dir = os.path.join(res, "resources", "rime")
    user_dir = rime_user_dir()
    # 增量更新器：若随包分发则可用；本地开发目录也有
    try:
        import updater
    except ImportError:
        updater = None
    required = [os.path.join(rime_dir, f) for f in SCHEME_FILES]
    missing = [p for p in required if not os.path.exists(p)]
    if missing:
        say("安装失败", "安装包资源不完整，缺少：\n" + "\n".join(missing), fatal=True)
        return 1

    os.makedirs(user_dir, exist_ok=True)
    changed = []
    for src in required:
        if copy_if_changed(src, os.path.join(user_dir, os.path.basename(src))):
            changed.append(os.path.basename(src))

    status = merge_schema_list(os.path.join(user_dir, "default.custom.yaml"))
    if status != "unchanged":
        changed.append("方案列表(species 置首位)")

    if changed:
        msg = (
            "安装完成！\n\n已更新：\n  - " + "\n  - ".join(changed) +
            "\n\n请切换一次输入法（或在 Rime 菜单里选择「重新部署」）后生效，"
            "首次部署约需 1~2 分钟。\n"
            "试试输入 cfd，应出现「菜粉蝶 Pieris rapae」。\n\n"
            f"词库目录：{user_dir}"
        )
    else:
        msg = "物种名方案已是最新版，无需重复安装。\n\n试试输入 cfd。"

    # 安装/已是最新后，静默检查在线词库是否有更新；有则自动增量下载
    if updater is not None and os.environ.get("RIME_SKIP_UPDATE") != "1":
        try:
            ur = updater.check_and_apply(user_dir=user_dir, quiet=True)
            if ur.get("ok") and ur.get("applied"):
                msg += (
                    f"\n\n已自动更新词库到 {ur['new_version']}"
                    f"（{ur['applied']} 个文件，{ur.get('note', '')}）。"
                )
        except Exception:
            pass  # 离线或源不可用时不影响安装结果

    say("物种名输入法", msg)
    return 0


def bundled_ime_installer():
    """找到随包分发的 Rime 输入法安装程序。"""
    res = resource_dir()
    if sys.platform == "darwin":
        candidates = sorted(glob.glob(os.path.join(res, "rime_installers", "Squirrel-*.pkg")))
    else:
        candidates = sorted(glob.glob(os.path.join(res, "rime_installers", "weasel-*-installer.exe")))
    return candidates[-1] if candidates else None


def main():
    # --check-update：只检查/应用词库更新，不重装方案
    if "--check-update" in sys.argv or "--apply-update" in sys.argv:
        try:
            import updater
        except ImportError:
            say("词库更新", "更新器模块缺失，请重新下载完整安装包。", fatal=True)
            return 2
        dry = "--check-update" in sys.argv
        r = updater.check_and_apply(dry_run=dry)
        if not r.get("ok"):
            say("词库更新失败", r.get("error", "未知错误"), fatal=True)
            return 2
        if r.get("errors"):
            say("词库更新不完整", "以下文件下载失败：" + ", ".join(r["errors"]), fatal=True)
            return 3
        if r.get("applied") or dry:
            title = "词库更新检查" if dry else "词库更新完成"
            body = (
                (f"发现新版本 {r['new_version']}（{r['version'] or '未安装'}），"
                 f"共 {len(r['changes'])} 个文件待更新。\n{r.get('note','')}\n\n"
                 if dry else
                 f"已更新到 {r['new_version']}（{r['applied']} 个文件）。\n{r.get('note','')}\n\n")
                + "请切换一次输入法或重新部署 Rime 后生效。"
            )
            say(title, body)
        else:
            say("词库已是最新", f"当前版本 {r['new_version']}，无需更新。")
        return 0

    force_no_ime = os.environ.get("RIME_FORCE_NO_IME") == "1"
    if not force_no_ime and rime_installed():
        return install()

    name = "鼠须管（Squirrel）" if sys.platform == "darwin" else "小狼毫（Weasel）"
    ime = bundled_ime_installer()
    if ime:
        say(
            "需要先安装 Rime 输入法",
            f"没有检测到 Rime 输入法。\n\n"
            f"安装包里已自带「{name}」安装程序：\n{os.path.basename(ime)}\n\n"
            "已为你打开所在文件夹，请双击运行并完成安装，"
            "然后重新运行本词库安装器。",
            fatal=True,
        )
        open_folder(os.path.dirname(ime))
    else:
        say(
            "需要先安装 Rime 输入法",
            f"没有检测到 Rime 输入法，且安装包内未找到「{name}」安装程序。\n\n"
            "已为你打开 Rime 官网下载页，装好后重新运行本安装器。",
            fatal=True,
        )
        try:
            webbrowser.open(RIME_SITE)
        except Exception:
            pass
    return 2


if __name__ == "__main__":
    sys.exit(main())
