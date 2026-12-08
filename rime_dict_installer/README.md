# 物种名输入法（Rime / 小狼毫 · 鼠须管）

把 **73.5 万条**「中文名 拉丁名」词条装进 Rime 输入法。输入中文拼音首字母即可出词，
例如 `cfd` → `菜粉蝶 Pieris rapae`、`qcm` → `鞘翅目 Coleoptera`。
界/门/纲/目/科/属等高阶元排在种名之前，异名用 `->` 标注。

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

安装后默认方案即「物种名」，直接敲首字母出词；也支持全拼、普通中文输入。
详见 [分发说明.md](分发说明.md)。

## 目录说明

- `installer.py` — 跨平台安装器源码（部署独立 species 方案）
- `build_windows.bat` — Windows 一键打包脚本
- `分发说明.md` — 给朋友的使用说明
