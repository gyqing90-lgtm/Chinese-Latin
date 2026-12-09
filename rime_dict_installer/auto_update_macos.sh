#!/bin/sh
# 物种名输入法 - macOS 后台静默词库更新器
# 由 launchd 定时调用（登录时 + 每小时），无窗口。
# 调用随包安装的 species_updater.py（纯 Python 标准库），只更新 config 组，
# Windows 预编译 bin 由 updater 内部平台过滤跳过，鼠须管自行编译。

RIME_DIR="$HOME/Library/Rime"
UPDATER="$RIME_DIR/species_updater.py"
LOG="$RIME_DIR/auto_update.log"

# 确保日志与更新器目录存在（launchd 首次触发可能早于 Rime 目录就绪）
mkdir -p "$RIME_DIR" 2>/dev/null

# 找系统 python3：优先 /usr/bin/python3（macOS 自带），其次 PATH 中的 python3
PY=""
if [ -x /usr/bin/python3 ]; then
    PY=/usr/bin/python3
elif command -v python3 >/dev/null 2>&1; then
    PY=$(command -v python3)
fi

log_line() {
    printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$LOG" 2>/dev/null
}

if [ -z "$PY" ]; then
    log_line "未找到 python3，跳过本次更新"
    exit 0
fi

if [ ! -f "$UPDATER" ]; then
    log_line "更新器 species_updater.py 不存在，跳过本次更新"
    exit 0
fi

log_line "===== 检查词库更新 ====="
# updater.py 的详细输出（stdout/stderr）全部追加到同一日志，避免重复写入
"$PY" "$UPDATER" --apply >> "$LOG" 2>&1
rc=$?

if [ $rc -eq 0 ]; then
    # 更新完成后让鼠须管重新加载词库：轻量的方式是 killall Squirrel，
    # 系统会随下次输入自动拉起；失败也不影响已落盘的词库（下次部署生效）。
    if pgrep -x Squirrel >/dev/null 2>&1; then
        killall Squirrel >> "$LOG" 2>&1 && log_line "已重启鼠须管使词库生效"
    fi
else
    log_line "更新器返回码 $rc，本次未完成（下次定时任务会重试）"
fi

# 控制日志体积：超过 1MB 保留最后 500 行
if [ -f "$LOG" ]; then
    sz=$(wc -c < "$LOG" | tr -d ' ')
    if [ "${sz:-0}" -gt 1048576 ]; then
        tail -n 500 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
    fi
fi

exit 0
