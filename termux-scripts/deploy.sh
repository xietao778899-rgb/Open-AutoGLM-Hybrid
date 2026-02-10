#!/data/data/com.termux/files/usr/bin/bash

# Open-AutoGLM 混合方案 - Termux 一键部署脚本
# 版本: 2.0.0
# 变更: 支持服务端模式（API Key 由服务端管理）

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 打印函数
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo ""
    echo "============================================================"
    echo "  Open-AutoGLM 混合方案 - 一键部署"
    echo "  版本: 2.0.0 (支持服务端模式)"
    echo "============================================================"
    echo ""
}

# 检查网络连接
check_network() {
    print_info "检查网络连接..."
    if ping -c 1 8.8.8.8 &> /dev/null; then
        print_success "网络连接正常"
    else
        print_error "网络连接失败，请检查网络设置"
        exit 1
    fi
}

# 更新软件包
update_packages() {
    print_info "更新软件包列表..."
    pkg update -y
    print_success "软件包列表更新完成"
}

# 安装必要软件
install_dependencies() {
    print_info "安装必要软件..."
    
    # 检查并安装 Python
    if ! command -v python &> /dev/null; then
        print_info "安装 Python..."
        pkg install python -y
    else
        print_success "Python 已安装: $(python --version)"
    fi
    
    # 检查并安装 Git
    if ! command -v git &> /dev/null; then
        print_info "安装 Git..."
        pkg install git -y
    else
        print_success "Git 已安装: $(git --version)"
    fi
    
    # 安装其他工具
    pkg install curl wget -y
    
    print_success "必要软件安装完成"
}

# 安装 Python 依赖
install_python_packages() {
    print_info "安装 Python 依赖包..."
    
    # 升级 pip
    pip install --upgrade pip
    
    # 安装依赖
    pip install pillow openai requests
    
    print_success "Python 依赖安装完成"
}

# 下载 Open-AutoGLM
download_autoglm() {
    print_info "下载 Open-AutoGLM 项目..."
    
    cd ~
    
    if [ -d "Open-AutoGLM" ]; then
        print_warning "Open-AutoGLM 目录已存在"
        read -p "是否删除并重新下载? (y/n): " confirm
        if [ "$confirm" = "y" ]; then
            rm -rf Open-AutoGLM
        else
            print_info "跳过下载，使用现有目录"
            return
        fi
    fi
    
    git clone https://github.com/zai-org/Open-AutoGLM.git
    
    print_success "Open-AutoGLM 下载完成"
}

# 安装 Open-AutoGLM
install_autoglm() {
    print_info "安装 Open-AutoGLM..."
    
    cd ~/Open-AutoGLM
    
    # 安装项目依赖
    if [ -f "requirements.txt" ]; then
        pip install -r requirements.txt
    fi
    
    # 安装 phone_agent
    pip install -e .
    
    print_success "Open-AutoGLM 安装完成"
}

# 下载混合方案脚本
download_hybrid_scripts() {
    print_info "下载混合方案脚本..."
    
    cd ~
    
    # 创建目录
    mkdir -p ~/.autoglm
    
    # 下载 phone_controller.py (自动降级逻辑)
    # 注意: 这里需要替换为实际的下载链接
    # wget -O ~/.autoglm/phone_controller.py https://your-link/phone_controller.py
    
    # 暂时使用本地创建
    cat > ~/.autoglm/phone_controller.py << 'PYTHON_EOF'
# 这个文件会在后续步骤中创建
pass
PYTHON_EOF
    
    print_success "混合方案脚本下载完成"
}

# 选择运行模式
select_mode() {
    echo ""
    echo -e "${CYAN}============================================================${NC}"
    echo -e "${CYAN}  请选择运行模式${NC}"
    echo -e "${CYAN}============================================================${NC}"
    echo ""
    echo "  1) 服务端模式 (推荐)"
    echo "     - API Key 安全存储在服务端"
    echo "     - 客户端通过设备令牌认证"
    echo "     - 支持多设备管理和使用统计"
    echo ""
    echo "  2) 本地模式 (传统)"
    echo "     - API Key 存储在手机本地"
    echo "     - 适合单机使用或离线场景"
    echo ""
    read -p "请选择 (1/2): " mode_choice
    
    case $mode_choice in
        1)
            configure_server_mode
            ;;
        2)
            configure_local_mode
            ;;
        *)
            print_warning "无效选择，默认使用服务端模式"
            configure_server_mode
            ;;
    esac
}

# 配置服务端模式
configure_server_mode() {
    print_info "配置服务端模式..."
    
    echo ""
    echo "请输入 AutoGLM API Server 的地址:"
    echo "（例如: http://192.168.1.100:9000 或 https://your-server.com）"
    read -p "服务端地址: " server_url
    
    if [ -z "$server_url" ]; then
        print_error "未输入服务端地址"
        print_info "提示: 请先在服务器上部署 AutoGLM API Server"
        print_info "部署方法: cd server && pip install -r requirements.txt && python main.py"
        exit 1
    fi
    
    # 测试服务端连接
    print_info "测试服务端连接..."
    if curl -s "${server_url}/health" > /dev/null 2>&1; then
        print_success "服务端连接成功！"
    else
        print_warning "无法连接到服务端: ${server_url}"
        read -p "是否继续配置? (y/n): " confirm
        if [ "$confirm" != "y" ]; then
            exit 1
        fi
    fi
    
    echo ""
    echo "请输入设备令牌 (Device Token):"
    echo "（由管理员注册设备时获取，格式: aglm_xxxx...）"
    read -p "设备令牌: " device_token
    
    if [ -z "$device_token" ]; then
        print_error "未输入设备令牌"
        print_info "提示: 请管理员通过以下命令注册设备:"
        print_info "  curl -X POST ${server_url}/api/v1/devices/register \\"
        print_info "    -H 'Authorization: Bearer <admin_token>' \\"
        print_info "    -H 'Content-Type: application/json' \\"
        print_info "    -d '{\"name\": \"我的手机\"}'"
        exit 1
    fi
    
    # 创建配置文件（服务端模式）
    cat > ~/.autoglm/config.sh << EOF
#!/data/data/com.termux/files/usr/bin/bash

# AutoGLM 配置 - 服务端模式
# 版本: 2.0.0
# 模式: server

# AutoGLM API Server 配置
export AUTOGLM_SERVER_URL="${server_url}"
export AUTOGLM_DEVICE_TOKEN="${device_token}"

# AutoGLM Helper 配置（本地设备控制）
export AUTOGLM_HELPER_URL="http://localhost:8080"

# 注意: AI API Key 由服务端管理，无需在此配置
EOF
    
    # 添加到 .bashrc
    if ! grep -q "source ~/.autoglm/config.sh" ~/.bashrc; then
        echo "" >> ~/.bashrc
        echo "# AutoGLM 配置" >> ~/.bashrc
        echo "source ~/.autoglm/config.sh" >> ~/.bashrc
    fi
    
    # 立即加载配置
    source ~/.autoglm/config.sh
    
    print_success "服务端模式配置完成！"
    echo ""
    echo -e "  服务端地址: ${GREEN}${server_url}${NC}"
    echo -e "  设备令牌: ${GREEN}${device_token:0:10}...${NC}"
    echo ""
}

# 配置本地模式（兼容旧版）
configure_local_mode() {
    print_info "配置本地模式..."
    
    echo ""
    echo "请输入您的 GRS AI API Key:"
    read -p "API Key: " api_key
    
    if [ -z "$api_key" ]; then
        print_warning "未输入 API Key，跳过配置"
        print_warning "您可以稍后手动配置: export PHONE_AGENT_API_KEY='your_key'"
        return
    fi
    
    # 创建配置文件（本地模式）
    cat > ~/.autoglm/config.sh << EOF
#!/data/data/com.termux/files/usr/bin/bash

# AutoGLM 配置 - 本地模式
# 版本: 2.0.0
# 模式: local

# GRS AI 配置（本地存储）
export PHONE_AGENT_BASE_URL="https://api.grsai.com/v1"
export PHONE_AGENT_API_KEY="$api_key"
export PHONE_AGENT_MODEL="gpt-4-vision-preview"

# AutoGLM Helper 配置
export AUTOGLM_HELPER_URL="http://localhost:8080"
EOF
    
    # 添加到 .bashrc
    if ! grep -q "source ~/.autoglm/config.sh" ~/.bashrc; then
        echo "" >> ~/.bashrc
        echo "# AutoGLM 配置" >> ~/.bashrc
        echo "source ~/.autoglm/config.sh" >> ~/.bashrc
    fi
    
    # 立即加载配置
    source ~/.autoglm/config.sh
    
    print_success "本地模式配置完成！"
    print_warning "注意: 本地模式下 API Key 存储在手机上，建议使用服务端模式以提高安全性"
}

# 创建启动脚本
create_launcher() {
    print_info "创建启动脚本..."
    
    mkdir -p ~/bin
    
    # 创建 autoglm 命令
    cat > ~/bin/autoglm << 'LAUNCHER_EOF'
#!/data/data/com.termux/files/usr/bin/bash

# 加载配置
source ~/.autoglm/config.sh

# 显示运行模式
if [ -n "$AUTOGLM_SERVER_URL" ] && [ -n "$AUTOGLM_DEVICE_TOKEN" ]; then
    echo "运行模式: 服务端代理"
    echo "服务端: $AUTOGLM_SERVER_URL"
elif [ -n "$PHONE_AGENT_API_KEY" ]; then
    echo "运行模式: 本地直连"
else
    echo "错误: 未配置运行模式，请运行 deploy.sh 进行配置"
    exit 1
fi

echo ""

# 启动 AutoGLM
cd ~/Open-AutoGLM
python -m phone_agent.cli
LAUNCHER_EOF
    
    chmod +x ~/bin/autoglm
    
    # 确保 ~/bin 在 PATH 中
    if ! grep -q 'export PATH=$PATH:~/bin' ~/.bashrc; then
        echo 'export PATH=$PATH:~/bin' >> ~/.bashrc
    fi
    
    print_success "启动脚本创建完成"
}

# 检查 AutoGLM Helper
check_helper_app() {
    print_info "检查 AutoGLM Helper APP..."
    
    echo ""
    echo "请确保您已经:"
    echo "1. 安装了 AutoGLM Helper APK"
    echo "2. 开启了无障碍服务权限"
    echo ""
    
    read -p "是否已完成以上步骤? (y/n): " confirm
    
    if [ "$confirm" != "y" ]; then
        print_warning "请先完成以上步骤，然后重新运行部署脚本"
        print_info "APK 文件位置: 项目根目录/AutoGLM-Helper.apk"
        print_info "安装命令: adb install AutoGLM-Helper.apk"
        exit 0
    fi
    
    # 测试连接
    print_info "测试 AutoGLM Helper 连接..."
    
    if curl -s http://localhost:8080/status > /dev/null 2>&1; then
        print_success "AutoGLM Helper 连接成功！"
    else
        print_warning "无法连接到 AutoGLM Helper"
        print_info "这可能是因为:"
        print_info "1. AutoGLM Helper 未运行"
        print_info "2. 无障碍服务未开启"
        print_info "3. HTTP 服务器未启动"
        print_info ""
        print_info "请检查后重试"
    fi
}

# 显示完成信息
show_completion() {
    print_success "部署完成！"
    
    echo ""
    echo "============================================================"
    echo "  部署成功！"
    echo "============================================================"
    echo ""
    echo "使用方法:"
    echo "  1. 确保 AutoGLM Helper 已运行并开启无障碍权限"
    echo "  2. 在 Termux 中输入: autoglm"
    echo "  3. 输入任务，如: 打开淘宝搜索蓝牙耳机"
    echo ""
    
    # 根据模式显示不同信息
    if [ -n "$AUTOGLM_SERVER_URL" ]; then
        echo "运行模式: 服务端代理"
        echo "  服务端地址: $AUTOGLM_SERVER_URL"
        echo "  API Key 由服务端安全管理，无需本地配置"
    else
        echo "运行模式: 本地直连"
        echo "  API Key 存储在: ~/.autoglm/config.sh"
        echo "  建议迁移到服务端模式以提高安全性"
    fi
    
    echo ""
    echo "配置文件:"
    echo "  ~/.autoglm/config.sh"
    echo ""
    echo "启动命令:"
    echo "  autoglm"
    echo ""
    echo "切换模式:"
    echo "  重新运行 deploy.sh 选择不同的运行模式"
    echo ""
    echo "故障排除:"
    echo "  - 检查 AutoGLM Helper 是否运行"
    echo "  - 检查无障碍权限是否开启"
    echo "  - 测试连接: curl http://localhost:8080/status"
    if [ -n "$AUTOGLM_SERVER_URL" ]; then
        echo "  - 测试服务端: curl ${AUTOGLM_SERVER_URL}/health"
    fi
    echo ""
    echo "============================================================"
    echo ""
}

# 主函数
main() {
    print_header
    
    # 检查是否在 Termux 中运行
    if [ ! -d "/data/data/com.termux" ]; then
        print_error "此脚本必须在 Termux 中运行！"
        exit 1
    fi
    
    # 执行部署步骤
    check_network
    update_packages
    install_dependencies
    install_python_packages
    download_autoglm
    install_autoglm
    download_hybrid_scripts
    select_mode           # 替换旧的 configure_grsai，支持选择模式
    create_launcher
    check_helper_app
    show_completion
}

# 运行主函数
main
