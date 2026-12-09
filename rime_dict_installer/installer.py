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


def _install_log(msg):
    log_path = os.environ.get("RIME_INSTALLER_LOG")
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[autoupdate] {msg}\n")
        except Exception:
            pass


def find_bundled(name):
    """在打包资源根目录里找一个文件，兼容 PyInstaller 的多个资源位置。"""
    res = resource_dir()
    candidates = [
        os.path.join(res, name),
        os.path.join(res, "resources", name),
    ]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(os.path.join(sys._MEIPASS, name))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def setup_macos_autoupdate(res, user_dir):
    """把更新器与 launchd 任务装到用户目录，实现零操作后台更新。

    返回 (ok, detail)。任何失败都不影响安装主流程。
    """
    try:
        # 1) 找随包资源：updater.py 源码 + shell 包装 + plist 模板
        updater_src = find_bundled("updater.py")
        sh_src = find_bundled("auto_update_macos.sh")
        plist_src = find_bundled("com.rime.species.autoupdate.plist")
        missing = [n for n, p in (
            ("updater.py", updater_src),
            ("auto_update_macos.sh", sh_src),
            ("com.rime.species.autoupdate.plist", plist_src),
        ) if not p]
        if missing:
            return False, "缺少随包资源：" + ", ".join(missing)

        os.makedirs(user_dir, exist_ok=True)
        # 2) 复制到 Rime 用户目录（用真实 Rime 目录，不用 override，避免 plist 指向测试路径）
        real_rime = os.path.expanduser("~/Library/Rime")
        if os.environ.get("RIME_USER_DIR_OVERRIDE"):
            real_rime = os.path.abspath(os.environ["RIME_USER_DIR_OVERRIDE"])
        os.makedirs(real_rime, exist_ok=True)

        updater_dst = os.path.join(real_rime, "species_updater.py")
        sh_dst = os.path.join(real_rime, "auto_update_macos.sh")
        shutil.copyfile(updater_src, updater_dst)
        shutil.copyfile(sh_src, sh_dst)
        os.chmod(sh_dst, 0o755)
        _install_log(f"已安装更新器：{updater_dst}")

        # 3) 生成 plist（替换路径占位符）
        label = "com.rime.species.autoupdate"
        plist_dst = os.path.join(os.path.expanduser("~/Library/LaunchAgents"), label + ".plist")
        with open(plist_src, encoding="utf-8") as f:
            content = f.read()
        content = content.replace("__AUTO_UPDATE_SH__", sh_dst)
        content = content.replace("__RIME_DIR__", real_rime)
        os.makedirs(os.path.dirname(plist_dst), exist_ok=True)
        with open(plist_dst, "w", encoding="utf-8") as f:
            f.write(content)
        _install_log(f"已写入 launchd 配置：{plist_dst}")

        # 4) 注册任务：先卸载旧的（忽略错误），再加载；幂等
        subprocess.run(["launchctl", "unload", plist_dst],
                       capture_output=True, timeout=15)
        r = subprocess.run(["launchctl", "load", plist_dst],
                           capture_output=True, text=True, timeout=15)
        if r.returncode != 0:
            _install_log(f"launchctl load 返回 {r.returncode}: {r.stderr.strip()}")
            return False, f"launchctl load 失败：{r.stderr.strip()}"

        _install_log("launchd 任务已注册（登录时 + 每小时）")
        return True, plist_dst
    except Exception as e:
        _install_log(f"setup_macos_autoupdate 异常：{e}")
        return False, str(e)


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

    # macOS：注册 launchd 后台任务，以后词库更新全自动，用户零操作
    if sys.platform == "darwin" and os.environ.get("RIME_SKIP_AUTOUPDATE") != "1":
        ok, detail = setup_macos_autoupdate(res, user_dir)
        if ok:
            msg += (
                "\n\n已开启后台自动更新：开机登录时和每小时静默检查一次，"
                "以后词库更新无需再运行安装器。"
                f"\n更新日志：{os.path.join(user_dir, 'auto_update.log')}"
            )
        # 注册失败也不弹错误，安装本身已成功；仅记录到日志
        else:
            _install_log(f"launchd 自动更新注册失败：{detail}")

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
