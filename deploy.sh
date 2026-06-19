#!/bin/bash
# ======================================================
# 四川熊猫俱乐部 - 一键部署脚本
# 在全新的 Ubuntu/CentOS 云服务器上运行此脚本即可完成部署
#
# 使用方法: curl ... | bash  或者把脚本传到服务器后执行
# ======================================================

set -e

echo "========================================"
echo "  熊猫俱乐部比赛管理系统 - 自动部署"
echo "========================================"
echo ""

# 检测操作系统
if command -v apt-get &> /dev/null; then
    PKG="apt-get"
    PKG_UPDATE="apt-get update -y"
    PKG_INSTALL="apt-get install -y"
elif command -v yum &> /dev/null; then
    PKG="yum"
    PKG_UPDATE="yum update -y"
    PKG_INSTALL="yum install -y"
else
    echo "不支持的操作系统，请使用 Ubuntu 或 CentOS"
    exit 1
fi

echo "[1/6] 安装系统依赖..."
$PKG_UPDATE
$PKG_INSTALL git python3 python3-pip python3-venv

# 安装 Docker（如果没有）
if ! command -v docker &> /dev/null; then
    echo "[2/6] 安装 Docker..."
    curl -fsSL https://get.docker.com | bash
    systemctl enable docker
    systemctl start docker
else
    echo "[2/6] Docker 已安装，跳过"
fi

# 安装 Docker Compose（如果没有）
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "[3/6] 安装 Docker Compose..."
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
else
    echo "[3/6] Docker Compose 已安装，跳过"
fi

# 克隆/部署项目
DEPLOY_DIR="/opt/panda-bot"
echo "[4/6] 部署项目到 $DEPLOY_DIR ..."
mkdir -p $DEPLOY_DIR

if [ -d "$DEPLOY_DIR/.git" ]; then
    cd $DEPLOY_DIR && git pull
else
    # 如果是手动上传的代码，跳过 git clone
    echo "请将项目代码上传到 $DEPLOY_DIR"
    echo "方法: scp -r Panda/* root@你的服务器IP:$DEPLOY_DIR/"
fi

# 创建 Python 虚拟环境并安装依赖
echo "[5/6] 安装 Python 依赖..."
cd $DEPLOY_DIR
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 创建 .env 文件（如果不存在）
if [ ! -f .env ]; then
    cp .env.example .env
    echo "已创建 .env 配置文件，请稍后修改"
fi

# 初始化数据库
echo "[6/6] 初始化数据库..."
source venv/bin/activate
python -m data.seed_schedule
python -m data.seed_players

echo ""
echo "========================================"
echo "  部署完成！"
echo "========================================"
echo ""
echo "后续步骤："
echo "1. 编辑配置: vim $DEPLOY_DIR/.env"
echo "   - 设置管理员微信ID"
echo "   - 确认群名称"
echo ""
echo "2. 启动 WeChatPadPro (Docker):"
echo "   cd $DEPLOY_DIR && docker-compose up -d wechat"
echo "   然后浏览器打开 http://服务器IP:5001 扫码登录"
echo ""
echo "3. 启动 Bot:"
echo "   cd $DEPLOY_DIR && source venv/bin/activate && python main.py &"
echo ""
echo "4. 设为开机自启:"
echo "   参考 README.md 中的 systemd 配置"
echo ""
