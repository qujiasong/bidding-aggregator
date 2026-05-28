#!/bin/bash
# Daily bidding scraper run script
# Called by cron at 0:00 UTC (8:00 AM Beijing time)
# Steps: backup → scrape → check → alert on failure

set -e

PROJECT_DIR="/opt/bidding-aggregator"
LOG_DIR="$PROJECT_DIR/logs"
DATE_STAMP=$(date +%Y%m%d)

cd "$PROJECT_DIR"

# Activate virtual environment
if [ -f "$PROJECT_DIR/venv/bin/activate" ]; then
    source "$PROJECT_DIR/venv/bin/activate"
fi

# Ensure log directory exists
mkdir -p "$LOG_DIR"

RUN_LOG="$LOG_DIR/daily_run_${DATE_STAMP}.log"

# ━━━━━━ Step 0: Backup Database ━━━━━━
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Backing up database..." | tee -a "$RUN_LOG"
python -m app.cli backup-db >> "$RUN_LOG" 2>&1

# ━━━━━━ Step 1: Run Pipeline ━━━━━━
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting scrape pipeline..." | tee -a "$RUN_LOG"
python -m app.cli run >> "$RUN_LOG" 2>&1
EXIT_CODE=$?

# ━━━━━━ Step 2: Check Result ━━━━━━
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Pipeline exit code: $EXIT_CODE" | tee -a "$RUN_LOG"

FAILED=$(grep -c "status=failed" "$RUN_LOG" 2>/dev/null || echo 0)
SUCCESS=$(grep -c "status=success" "$RUN_LOG" 2>/dev/null || echo 0)
NEW_COUNT=$(grep "New records saved:" "$RUN_LOG" 2>/dev/null | tail -1 | grep -o '[0-9]\+' || echo 0)

# ━━━━━━ Step 3: Alert on Failure ━━━━━━
if [ "$EXIT_CODE" -ne 0 ] || [ "$FAILED" -gt 0 ] || [ "$SUCCESS" -eq 0 ]; then
    ALERT_MSG="招标聚合工具 ${DATE_STAMP} 执行异常。
退出码: ${EXIT_CODE}
失败来源数: ${FAILED}
成功来源数: ${SUCCESS}
新增记录: ${NEW_COUNT}
请检查服务器日志: ${RUN_LOG}"

    python -m app.cli alert --subject "【告警】招标聚合工具异常 - ${DATE_STAMP}" --body "$ALERT_MSG" >> "$RUN_LOG" 2>&1
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Alert sent due to failures" | tee -a "$RUN_LOG"
elif [ "$NEW_COUNT" -eq 0 ]; then
    python -m app.cli alert --subject "【提醒】招标聚合工具 - ${DATE_STAMP} 无新增" --body "今日未发现新招标记录，可能来源暂无更新。" >> "$RUN_LOG" 2>&1
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Daily run complete." | tee -a "$RUN_LOG"

# Cleanup logs older than 30 days
find "$LOG_DIR" -name "daily_run_*.log" -mtime +30 -delete
