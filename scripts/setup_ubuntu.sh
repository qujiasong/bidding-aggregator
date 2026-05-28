#!/bin/bash
# Ubuntu/Debian 一键部署脚本
set -e

echo "=== 互联网招标信息聚合工具 - Ubuntu部署 ==="

# ---------- 1. System dependencies ----------
echo "[1/7] 安装系统依赖..."
apt-get update -qq
apt-get install -y -qq python3 python3-pip python3-venv sqlite3 nginx cron logrotate

# ---------- 2. Create user and directories ----------
echo "[2/7] 创建服务用户和目录..."
if ! id -u bidding &>/dev/null; then
    useradd -m -s /bin/bash bidding
fi

PROJECT_DIR="/opt/bidding-aggregator"
# Already extracted by the upload process

# ---------- 3. Python venv ----------
echo "[3/7] 创建 Python 虚拟环境..."
cd "$PROJECT_DIR"
python3 -m venv venv
venv/bin/pip install --upgrade pip -q
venv/bin/pip install -r requirements.txt -q

# ---------- 4. Environment config ----------
echo "[4/7] 配置环境变量..."
ENV_FILE="/etc/bidding-aggregator/env"
if [ ! -f "$ENV_FILE" ]; then
    tee "$ENV_FILE" > /dev/null << 'ENVEOF'
# 招标聚合工具环境变量
BIDDING_SMTP_HOST=smtp.qq.com
BIDDING_SMTP_PORT=465
BIDDING_SMTP_USER=1657488668@qq.com
BIDDING_SMTP_PASS=caarhjmbehiccjgg
BIDDING_EMAIL_TO=1657488668@qq.com
BIDDING_WEB_HOST=127.0.0.1
BIDDING_WEB_PORT=5000
BIDDING_WEB_USER=admin
BIDDING_WEB_PASS=change_this_password
BIDDING_API_KEY=
ENVEOF
    chmod 600 "$ENV_FILE"
    echo "  配置文件已创建: $ENV_FILE"
else
    echo "  配置文件已存在: $ENV_FILE"
fi

# ---------- 5. Initialize database ----------
echo "[5/7] 初始化数据库..."
cd "$PROJECT_DIR"
source "$ENV_FILE" && venv/bin/python -m app.cli init-db

# ---------- 6. Permissions ----------
echo "[6/7] 设置文件权限..."
chown -R bidding:bidding "$PROJECT_DIR"
mkdir -p "$PROJECT_DIR/data" "$PROJECT_DIR/logs"
chown -R bidding:bidding "$PROJECT_DIR/data" "$PROJECT_DIR/logs"

# ---------- 7. systemd + cron ----------
echo "[7/7] 配置 systemd 服务和定时任务..."

# Web service
tee /etc/systemd/system/bidding-web.service > /dev/null << 'UNITEOF'
[Unit]
Description=Bidding Aggregator Web Dashboard
After=network.target

[Service]
Type=simple
User=bidding
WorkingDirectory=/opt/bidding-aggregator
EnvironmentFile=/etc/bidding-aggregator/env
ExecStart=/opt/bidding-aggregator/venv/bin/gunicorn -w 2 -b 127.0.0.1:5000 'app:create_app()'
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNITEOF

# Cron job (8:00 AM Beijing time = 0:00 UTC)
tee /etc/cron.d/bidding-scraper > /dev/null << 'CRONEOF'
SHELL=/bin/bash
0 0 * * * bidding source /etc/bidding-aggregator/env && /opt/bidding-aggregator/scripts/daily_run.sh >> /opt/bidding-aggregator/logs/cron.log 2>&1
CRONEOF
chmod 644 /etc/cron.d/bidding-scraper

# Log rotation
tee /etc/logrotate.d/bidding-aggregator > /dev/null << 'LOGROTEOF'
/opt/bidding-aggregator/logs/*.log {
    daily
    rotate 30
    missingok
    notifempty
    copytruncate
    compress
}
LOGROTEOF

systemctl daemon-reload
systemctl enable bidding-web
systemctl start bidding-web

# ---------- Verify ----------
sleep 2
echo ""
if systemctl is-active --quiet bidding-web; then
    echo "  Web 服务: 运行中"
else
    echo "  Web 服务: 启动失败，请检查: journalctl -u bidding-web"
fi

echo "=== 部署完成 ==="
echo "Web 面板: http://118.89.16.38:5000"
echo "定时任务: 每天 8:00 AM (北京时间) 自动运行"
echo "测试命令: cd /opt/bidding-aggregator && source /etc/bidding-aggregator/env && venv/bin/python -m app.cli run"
