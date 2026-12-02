@echo off
REM 飞牛 NAS 自动化部署脚本
REM 使用方法：在 Windows 上运行此脚本

echo ==================================
echo 🏠 家庭点餐系统 - 飞牛 NAS 部署
echo ==================================
echo.

set NAS_IP=192.168.3.58
set NAS_USER=yhq
set NAS_PASS=aa565111
set PROJECT_DIR=E:\下载\家庭点餐软件

echo [1/4] 检查网络连接...
ping %NAS_IP% -n 2 | find "回复" >nul
if %errorlevel% neq 0 (
    echo ❌ 无法连接到飞牛 NAS，请检查网络
    pause
    exit /b 1
)
echo ✅ 网络已连接

echo.
echo [2/4] 上传项目文件...
scp -o StrictHostKeyChecking=no -r "%PROJECT_DIR%" %NAS_USER%@%NAS_IP%:/volume1/
if %errorlevel% neq 0 (
    echo ⚠️ SCP 上传失败，请手动上传项目文件
    echo 然后按回车键继续...
    pause
)
echo ✅ 文件已上传

echo.
echo [3/4] SSH 连接并部署...
echo yhq | ssh -o StrictHostKeyChecking=no %NAS_USER%@%NAS_IP% "cd /volume1/家庭点餐软件 && mkdir -p data && docker-compose up -d --build"

echo.
echo [4/4] 检查部署状态...
echo yhq | ssh -o StrictHostKeyChecking=no %NAS_USER%@%NAS_IP% "cd /volume1/家庭点餐软件 && docker-compose ps"

echo.
echo ==================================
echo 🎉 部署完成！
echo ==================================
echo.
echo 📋 访问地址：
echo   登录页:     http://%NAS_IP%:8888/login
echo   管理后台:   http://%NAS_IP%:8888/admin
echo   后厨大屏:   http://%NAS_IP%:8888/kitchen
echo   API 文档:   http://%NAS_IP%:8889/docs
echo.
echo 📝 首次使用：
echo   1. 打开登录页，切换到'注册'标签
echo   2. 注册管理员账号（勾选'设为管理员'）
echo   3. 登录进入管理后台
echo   4. 添加菜单（选择餐段）
echo   5. 开始点餐！
echo.
pause
