# Rime 物种名词库安装器

把 122 万条「中文名(拉丁名)」词条装进 Rime 输入法。输入中文拼音首字母即可出词，
例如 `ysk` → `罂粟科(Papaveraceae)`。

## 下载

| 系统 | 文件 |
|---|---|
| Windows | [Windows 安装包 exe](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-installer-Windows.exe)（双击即可运行） |
| macOS | [macOS 安装包](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-installer-macOS.zip) |
| Windows（源码） | [源码与资源包](https://bioidhub-fsw.oss-cn-hangzhou.aliyuncs.com/rime-species-dict/Rime-species-dict-source-and-resources.zip)（双击 `build_windows.bat` 可自行生成 exe） |

也可从本仓库 [Releases](../../releases/tag/rime-dict-v1.0.0) 下载附件：
`Rime-species-dict-installer-Windows.exe`（Windows 安装包）、
`Rime-species-dict-installer-macOS.zip`（macOS 安装包）、
`Rime-species-dict-source-and-resources.zip`（Windows 打包用源码与资源）。

## 用法

详见 [分发说明.md](分发说明.md)。

## 目录说明

- `installer.py` — 跨平台安装器源码
- `build_windows.bat` — Windows 一键打包脚本
- `分发说明.md` — 给朋友的使用说明
