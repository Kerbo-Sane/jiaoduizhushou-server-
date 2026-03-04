#!/bin/bash
# ============================================
#  电信科协排版校对助手 — Ubuntu 一键部署脚本
# ============================================

set -e

APP_DIR="/opt/proofreading-tool"
SERVICE_NAME="proofreading"

echo ""
echo "============================================"
echo "  电信科协排版校对助手 — 开始部署"
echo "============================================"
echo ""

# 1. 安装系统依赖
echo "[1/5] 安装系统依赖..."
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip > /dev/null 2>&1
echo "      系统依赖已就绪"

# 2. 创建项目目录
echo "[2/5] 部署项目文件..."
mkdir -p $APP_DIR
cp -r ./* $APP_DIR/
mkdir -p $APP_DIR/uploads
echo "      项目文件已部署到 $APP_DIR"

# 3. 创建虚拟环境并安装依赖
echo "[3/5] 安装 Python 依赖..."
cd $APP_DIR
python3 -m venv venv
$APP_DIR/venv/bin/pip install --upgrade pip -q
$APP_DIR/venv/bin/pip install -r requirements.txt -q
echo "      Python 依赖已安装"

# 4. 配置 systemd 服务
echo "[4/5] 配置系统服务..."
cp $APP_DIR/proofreading.service /etc/systemd/system/${SERVICE_NAME}.service
systemctl daemon-reload
systemctl enable ${SERVICE_NAME}
systemctl restart ${SERVICE_NAME}
echo "      服务已启动并设为开机自启"

# 5. 检查状态
echo "[5/5] 检查服务状态..."
sleep 2
if systemctl is-active --quiet ${SERVICE_NAME}; then
    echo ""
    echo "============================================"
    echo "  部署成功！"
    echo "============================================"
    echo ""
    echo "  访问地址: http://你的服务器IP:5000"
    echo ""
    echo "  常用命令："
    echo "    查看状态:  systemctl status ${SERVICE_NAME}"
    echo "    重启服务:  systemctl restart ${SERVICE_NAME}"
    echo "    停止服务:  systemctl stop ${SERVICE_NAME}"
    echo "    查看日志:  journalctl -u ${SERVICE_NAME} -f"
    echo ""
else
    echo ""
    echo "[错误] 服务启动失败，请检查日志："
    echo "  journalctl -u ${SERVICE_NAME} -n 20"
    echo ""
fi
