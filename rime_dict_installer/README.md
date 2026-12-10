# 物种名输入法（Rime / 小狼毫 · 鼠须管）

把 **154 万条**「中文名 拉丁名」词条装进 Rime 输入法。输入中文拼音首字母即可出词，
例如 `cfd` → `菜粉蝶 Pieris rapae`、`qcm` → `鞘翅目 Coleoptera`。
界/门/纲/目/科/属等高阶元排在种名之前，异名用 `->` 标注。

## 下载

| 系统 | 文件 | 说明 |
|---|---|---|
| **Windows** | [一键安装版](https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/Rime-species-dict-installer-Windows.zip)（[OSS 镜像](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-installer-Windows.zip)） | 解压后双击 `一键安装.bat`，约 1 分钟装好 |
| **macOS** | [macOS 安装包](https://github.com/gyqing90-lgtm/Chinese-Latin/releases/download/rime-dict-v1.0.0/Rime-species-dict-installer-macOS.zip)（[OSS 镜像](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-installer-macOS.zip)） | 解压后双击 app 安装 |

两个包都内置最新版 154 万条词库，装好即用。

## 后台自动更新（用户零操作）

安装一次后，系统会在**登录时 + 每小时**静默检查词库版本，词库一更新就自动下载生效——不用双击、不用重装、无弹窗。两个平台都支持：

- **Windows**：计划任务 `RimeSpeciesDictAutoUpdate`，日志 `%APPDATA%\Rime\auto_update.log`。
- **macOS**：launchd 任务 `com.rime.species.autoupdate`，日志 `~/Library/Rime/auto_update.log`。

只下载变化的文件，校验 SHA256（坏了自动重下）；OSS 主源，失败自动切 GitHub。详见 [更新说明.txt](../../blob/main/rime_dict_installer/更新说明.txt)。

### 开发者：发布新词库

1. 替换 `resources/dict/config/`（配置）与 `resources/dict/build/`（预编译 bin）。
2. `python3 make_manifest.py --version <新版本> --note "<说明>"`。
3. 重打包两个 zip（含新版词库）后 `python3 upload_oss.py && python3 upload_github.py`。
用户端无需重装，后台任务自动拉取。版本清单：[manifest.json](../../blob/main/rime_dict_installer/manifest.json)。

## 用法

安装后默认方案即「物种名」，直接敲首字母出词；也支持全拼、普通中文输入。
详见 [分发说明.md](分发说明.md)。
