#!/bin/bash
# 飞牛 NAS 一键部署脚本
# 使用方法：在飞牛 NAS 上运行 ./deploy-nas.sh

set -e

echo "================================"
echo "🏠 家庭点餐系统部署脚本"
echo "================================"

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先在飞牛 NAS 上安装 Docker"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose 未安装，请先安装"
    exit 1
fi

echo "✅ Docker 已就绪"

# 进入项目目录
cd "$(dirname "$0")"

# 创建数据目录
mkdir -p data
echo "✅ 数据目录已创建"

# 拉取最新代码（如果是 Git 仓库）
if [ -d ".git" ]; then
    echo "📥 拉取最新代码..."
    git pull origin main
else
    echo "⚠️ 不是 Git 仓库，使用当前文件"
fi

# 构建并启动服务
echo "🔨 构建 Docker 镜像..."
docker-compose build --no-cache

echo "🚀 启动服务..."
docker-compose up -d

# 等待服务启动
sleep 5

# 检查状态
echo "🔍 检查服务状态..."
docker-compose ps

echo ""
echo "================================"
echo "🎉 部署完成！"
echo "================================"
echo ""
echo "📋 访问地址："
echo "  登录页:     http://192.168.3.58:8888/login"
echo "  管理后台:   http://192.168.3.58:8888/admin"
echo "  后厨大屏:   http://192.168.3.58:8888/kitchen"
echo "  API 文档:   http://192.168.3.58:8889/docs"
echo ""
echo "📝 首次使用步骤："
echo "  1. 打开登录页，切换到'注册'标签"
echo "  2. 注册管理员账号（勾选'设为管理员'）"
echo "  3. 登录进入管理后台"
echo "  4. 添加菜单（选择餐段：早餐/午餐/晚餐/夜宵）"
echo "  5. 开始点餐！"
echo ""
echo "================================"
