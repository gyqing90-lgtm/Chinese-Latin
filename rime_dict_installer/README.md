# 物种名输入法（Rime / 小狼毫 · 鼠须管）

把 **73.5 万条**「中文名 拉丁名」词条装进 Rime 输入法。输入中文拼音首字母即可出词，
例如 `cfd` → `菜粉蝶 Pieris rapae`、`qcm` → `鞘翅目 Coleoptera`。
界/门/纲/目/科/属等高阶元排在种名之前，异名用 `->` 标注。

## 下载（推荐：一键安装 + 后台自动更新）

| 系统 | 文件 | 说明 |
|---|---|---|
| **Windows（推荐）** | [一键安装自动更新版](https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/Rime-species-dict-autoupdate.zip)（[OSS 镜像](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-autoupdate.zip)） | 解压后双击 `一键安装.bat`。装一次即开启后台自动更新，以后词库更新**无需任何操作** |
| macOS | [macOS 安装包](https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/Rime-species-dict-installer-macOS.zip)（[OSS 镜像](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-installer-macOS.zip)） | 双击安装，装一次即开启后台自动更新，以后**无需任何操作** |
| Windows（旧版 exe） | [Windows 安装包 exe](https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/Rime-species-dict-installer-Windows.exe) | 旧方案，仍需重跑安装器才能更新词库；新用户请用上面的 zip |

## 后台自动更新（用户零操作）

安装一次后，系统会在**登录时 + 每小时**静默检查词库版本，词库一更新就自动下载生效——不用双击、不用重装、无弹窗。两个平台都已支持：

- **Windows**：注册计划任务 `RimeSpeciesDictAutoUpdate`，日志在 `%APPDATA%\Rime\auto_update.log`；不想用可在任务计划程序里禁用。
- **macOS**：注册 launchd 任务 `com.rime.species.autoupdate`，日志在 `~/Library/Rime/auto_update.log`；不想用可执行 `launchctl unload ~/Library/LaunchAgents/com.rime.species.autoupdate.plist`。

只下载变化的文件，校验 SHA256（坏了自动重下）；OSS 主源，失败自动切 GitHub。更新完自动重启输入法使其生效。
详见 [更新说明.txt](../../blob/main/rime_dict_installer/更新说明.txt)。

### 开发者：发布新词库

1. 替换 `resources/dict/config/`（配置）与 `resources/dict/build/`（预编译 bin）。
2. `python3 make_manifest.py --version <新版本> --note "<说明>"`。
3. `python3 upload_oss.py && python3 upload_github.py`。
用户端无需重装，后台任务自动拉取。版本清单：
[manifest.json](../../blob/main/rime_dict_installer/manifest.json)（OSS 地址 https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/manifest.json）。

## 用法

安装后默认方案即「物种名」，直接敲首字母出词；也支持全拼、普通中文输入。
详见 [分发说明.md](分发说明.md)。

## 目录说明

- `auto_update.ps1` / `setup_autoupdate.ps1` — Windows 后台静默更新器与计划任务注册
- `auto_update_macos.sh` / `com.rime.species.autoupdate.plist` — macOS 后台更新器与 launchd 任务
- `installer.py` / `updater.py` — 安装器与增量更新核心
- `make_manifest.py` / `manifest.json` — 版本清单生成与当前校验和
- `更新说明.txt` / `分发说明.md` — 用户使用说明
