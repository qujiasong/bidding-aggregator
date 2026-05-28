#!/bin/bash
# CentOS/RHEL 一键部署脚本
# Usage: sudo bash scripts/setup_centos.sh

set -e

echo "=== 互联网招标信息聚合工具 - CentOS/RHEL 部署 ==="

# ---------- 1. System dependencies ----------
echo "[1/7] 安装系统依赖..."
sudo dnf install -y python3.11 python3.11-devel python3.11-pip sqlite nginx cronie logrotate

# ---------- 2. Create user and directories ----------
echo "[2/7] 创建服务用户和目录..."
if ! id -u bidding &>/dev/null; then
    sudo useradd -m -s /bin/bash bidding
fi

PROJECT_DIR="/opt/bidding-aggregator"
sudo mkdir -p "$PROJECT_DIR"
sudo mkdir -p "$PROJECT_DIR/data"
sudo mkdir -p "$PROJECT_DIR/logs"
sudo chown -R bidding:bidding "$PROJECT_DIR"

# Copy project files (run from project source directory)
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$SCRIPT_DIR" != "$PROJECT_DIR" ]; then
    echo "Copying project files to $PROJECT_DIR..."
    sudo rsync -av --exclude='venv' --exclude='__pycache__' --exclude='*.pyc' \
        "$SCRIPT_DIR/" "$PROJECT_DIR/"
    sudo chown -R bidding:bidding "$PROJECT_DIR"
fi

# ---------- 3. Python venv ----------
echo "[3/7] 创建 Python 虚拟环境..."
cd "$PROJECT_DIR"
sudo -u bidding python3.11 -m venv venv
sudo -u bidding venv/bin/pip install --upgrade pip
sudo -u bidding venv/bin/pip install -r requirements.txt

# ---------- 4. Environment config ----------
echo "[4/7] 配置环境变量..."
ENV_FILE="/etc/bidding-aggregator/env"
if [ ! -f "$ENV_FILE" ]; then
    sudo tee "$ENV_FILE" > /dev/null << 'ENVEOF'
# 招标聚合工具环境变量
# 请修改以下配置

# --- 邮件配置（必填）---
# 发件邮箱 SMTP 配置（推荐使用 163 邮箱，端口 465）
BIDDING_SMTP_HOST=smtp.163.com
BIDDING_SMTP_PORT=465
BIDDING_SMTP_USER=your_email@163.com
BIDDING_SMTP_PASS=your_smtp_password
BIDDING_EMAIL_TO=receive_email@qq.com

# --- Web 面板 ---
BIDDING_WEB_HOST=127.0.0.1
BIDDING_WEB_PORT=5000
BIDDING_WEB_USER=admin
BIDDING_WEB_PASS=change_this_password

# --- 第三方招标 API（可选，用于兜底）---
# 注册地址: https://apispace.com
BIDDING_API_KEY=

ENVEOF
    sudo chmod 600 "$ENV_FILE"
    echo "  配置文件已创建: $ENV_FILE"
    echo "  >>> 请编辑此文件填入真实的 SMTP 账号密码 <<<"
else
    echo "  配置文件已存在: $ENV_FILE"
fi

# ---------- 5. Initialize database ----------
echo "[5/7] 初始化数据库..."
cd "$PROJECT_DIR"
sudo -u bidding bash -c "source /etc/bidding-aggregator/env && venv/bin/python -m app.cli init-db"

# ---------- 6. systemd service ----------
echo "[6/7] 配置 systemd 服务和定时任务..."

# Web service
sudo tee /etc/systemd/system/bidding-web.service > /dev/null << 'UNITEOF'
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

# Cron job (8:00 AM Beijing time daily)
sudo tee /etc/cron.d/bidding-scraper > /dev/null << 'CRONEOF'
SHELL=/bin/bash
0 8 * * * bidding source /etc/bidding-aggregator/env && /opt/bidding-aggregator/scripts/daily_run.sh >> /opt/bidding-aggregator/logs/cron.log 2>&1
CRONEOF
sudo chmod 644 /etc/cron.d/bidding-scraper

# ---------- Log rotation ----------
sudo tee /etc/logrotate.d/bidding-aggregator > /dev/null << 'LOGROTEOF'
/opt/bidding-aggregator/logs/*.log {
    daily
    rotate 30
    missingok
    notifempty
    copytruncate
    compress
}
LOGROTEOF

sudo systemctl daemon-reload
sudo systemctl enable bidding-web
sudo systemctl start bidding-web

# ---------- 7. Verify ----------
echo "[7/7] 验证部署..."
sleep 2
if sudo systemctl is-active --quiet bidding-web; then
    echo "  Web 服务: 运行中 (http://127.0.0.1:5000)"
else
    echo "  Web 服务: 启动失败，请检查日志: sudo journalctl -u bidding-web"
fi

echo ""
echo "=== 部署完成 ==="
echo ""
echo "接下来请完成以下步骤："
echo "1. 编辑环境变量文件: sudo vi /etc/bidding-aggregator/env"
echo "   - 填入你的 SMTP 邮箱账号密码"
echo "   - 修改 Web 登录密码"
echo "2. 测试抓取: cd /opt/bidding-aggregator && source /etc/bidding-aggregator/env && venv/bin/python -m app.cli run"
echo "3. 测试邮件: venv/bin/python -m app.cli test-email"
echo "4. 查看状态: venv/bin/python -m app.cli status"
echo ""
echo "Web 面板: http://服务器IP:5000 (需先配置防火墙/nginx)"
echo "定时任务: 每天 8:00 AM 自动运行"
