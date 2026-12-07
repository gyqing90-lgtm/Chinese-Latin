#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rime 物种名词库安装器（macOS / Windows 共用核心）。

行为：
1. 检测是否已安装 Rime 输入法（鼠须管 / 小狼毫）。
2. 未安装 -> 弹窗提示运行安装包内自带的输入法安装程序，并打开其所在文件夹。
3. 已安装 -> 复制词库源文件与预编译表，幂等写入 schema 补丁，不覆盖用户已有配置。
"""

import glob
import os
import shutil
import subprocess
import sys
import webbrowser

DICT = "species_latin"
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
        # sys.executable 为 Contents/MacOS/xxx，向上两级是 .app/Contents
        contents = os.path.dirname(os.path.dirname(sys.executable))
        candidates.extend([
            os.path.join(contents, "Resources"),
            os.path.join(contents, "Frameworks"),
        ])
    candidates.append(os.path.dirname(os.path.abspath(__file__)))
    checked = []
    for c in candidates:
        checked.append(c)
        if os.path.isfile(os.path.join(c, "resources", f"{DICT}.dict.yaml")):
            return c
    # 找不到时返回第一个候选，让调用方给出明确的缺资源提示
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


# ---------- schema 补丁 ----------

PATCH_TRANSLATOR = "- \"table_translator@species_latin\""
PATCH_SETTINGS = [
    "  \"species_latin\":",
    "    dictionary: species_latin",
    "    enable_completion: false",
    "    enable_sentence: false",
    "    initial_quality: 1",
]
FULL_PATCH = [
    "patch:",
    "  \"engine/translators/+\":",
    "    " + PATCH_TRANSLATOR,
] + PATCH_SETTINGS


def merge_patch(path):
    """把词库翻译器挂到 luna_pinyin.custom.yaml，幂等且尽量保留用户配置。"""
    marker = "table_translator@species_latin"
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(FULL_PATCH) + "\n")
        return "created"

    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()

    if any(marker in line for line in lines):
        return "unchanged"

    # 备份原文件
    shutil.copy2(path, path + ".bak")

    patch_idx = next((i for i, line in enumerate(lines) if line.strip() == "patch:"), None)
    if patch_idx is None:
        lines.append("patch:")
        lines.extend(FULL_PATCH[1:])
    else:
        # 找到 engine/translators/+ 列表，插到列表末尾；否则在文件末尾追加
        key_idx = next(
            (i for i, line in enumerate(lines) if "engine/translators/+" in line),
            None,
        )
        if key_idx is not None:
            indent = len(lines[key_idx]) - len(lines[key_idx].lstrip())
            item = " " * (indent + 2) + PATCH_TRANSLATOR
            insert_at = key_idx + 1
            while insert_at < len(lines):
                stripped = lines[insert_at].strip()
                if stripped.startswith("- ") or not stripped:
                    insert_at += 1
                else:
                    break
            lines.insert(insert_at, item)
        else:
            lines.extend([
                "  \"engine/translators/+\":",
                "    " + PATCH_TRANSLATOR,
            ])
        lines.extend(PATCH_SETTINGS)

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return "updated"


# ---------- 安装 ----------

def copy_if_changed(src, dst):
    if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src):
        # 大小相同视为已安装（版本相同），避免反复覆盖
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        shutil.copy2(dst, dst + ".bak")
    shutil.copy2(src, dst)
    return True


def install():
    res = resource_dir()
    user_dir = rime_user_dir()
    required = [
        os.path.join(res, "resources", f"{DICT}.dict.yaml"),
        os.path.join(res, "resources", "build", f"{DICT}.table.bin"),
        os.path.join(res, "resources", "build", f"{DICT}.prism.bin"),
        os.path.join(res, "resources", "build", f"{DICT}.reverse.bin"),
    ]
    missing = [p for p in required if not os.path.exists(p)]
    if missing:
        say("安装失败", "安装包资源不完整，缺少：\n" + "\n".join(missing), fatal=True)
        return 1

    os.makedirs(user_dir, exist_ok=True)
    changed = []
    if copy_if_changed(required[0], os.path.join(user_dir, f"{DICT}.dict.yaml")):
        changed.append("词库源文件")
    for src in required[1:]:
        if copy_if_changed(src, os.path.join(user_dir, "build", os.path.basename(src))):
            changed.append(os.path.basename(src))

    status = merge_patch(os.path.join(user_dir, "luna_pinyin.custom.yaml"))
    if status != "unchanged":
        changed.append("输入方案补丁")

    if changed:
        msg = (
            "安装完成！\n\n已更新：\n  - " + "\n  - ".join(changed) +
            "\n\n请切换一次输入法（或在 Rime 菜单里选择「重新部署」）后生效。\n"
            "试试输入 ysk，应出现「罂粟科(Papaveraceae)」。\n\n"
            f"词库目录：{user_dir}"
        )
    else:
        msg = "词库已是最新版，无需重复安装。\n\n试试输入 ysk。"
    say("Rime 物种名词库", msg)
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
