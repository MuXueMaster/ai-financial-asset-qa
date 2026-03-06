#!/bin/bash
# 部署脚本 - 生产环境部署

set -e  # 遇到错误立即退出

# 配置变量
PROJECT_NAME="finasset-qa"
BACKUP_DIR="/opt/backups"
DEPLOY_DIR="/opt/$PROJECT_NAME"
SERVICE_NAME="$PROJECT_NAME"
LOG_FILE="/var/log/$PROJECT_NAME/deploy.log"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING: $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR: $1${NC}"
    exit 1
}

# 检查权限
check_permissions() {
    log "检查部署权限..."
    
    if [[ $EUID -ne 0 ]]; then
        error "需要 root 权限运行此脚本"
    fi
    
    # 创建必要的目录
    mkdir -p "$BACKUP_DIR"
    mkdir -p "$(dirname "$LOG_FILE")"
    
    log "权限检查完成"
}

# 备份当前版本
backup_current() {
    log "备份当前版本..."
    
    if [[ -d "$DEPLOY_DIR" ]]; then
        BACKUP_NAME="$PROJECT_NAME-$(date +%Y%m%d_%H%M%S)"
        BACKUP_PATH="$BACKUP_DIR/$BACKUP_NAME"
        
        cp -r "$DEPLOY_DIR" "$BACKUP_PATH"
        log "备份完成: $BACKUP_PATH"
    else
        warn "部署目录不存在，跳过备份"
    fi
}

# 部署新版本
deploy_new() {
    log "部署新版本..."
    
    # 创建部署目录
    mkdir -p "$DEPLOY_DIR"
    
    # 停止服务
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        log "停止服务..."
        systemctl stop "$SERVICE_NAME"
    fi
    
    # 清理旧文件（保留配置）
    if [[ -d "$DEPLOY_DIR/backend" ]]; then
        rm -rf "$DEPLOY_DIR/backend/__pycache__"
        rm -rf "$DEPLOY_DIR/backend/api/__pycache__"
        rm -rf "$DEPLOY_DIR/backend/core/__pycache__"
        rm -rf "$DEPLOY_DIR/backend/knowledge/__pycache__"
        rm -rf "$DEPLOY_DIR/backend/tools/__pycache__"
    fi
    
    # 复制新文件
    log "复制应用文件..."
    cp -r backend/ "$DEPLOY_DIR/"
    cp -r frontend/ "$DEPLOY_DIR/"
    
    # 设置权限
    chown -R root:root "$DEPLOY_DIR"
    chmod +x "$DEPLOY_DIR/backend/main.py"
    
    log "文件复制完成"
}

# 安装依赖
install_dependencies() {
    log "安装依赖..."
    
    cd "$DEPLOY_DIR/backend"
    
    # 检查虚拟环境
    if [[ ! -d "venv" ]]; then
        log "创建虚拟环境..."
        python3 -m venv venv
    fi
    
    # 激活虚拟环境并安装依赖
    source venv/bin/activate
    pip install -r requirements.txt --no-cache-dir
    
    log "后端依赖安装完成"
    
    # 安装前端依赖
    cd "$DEPLOY_DIR/frontend"
    npm ci --production
    
    log "前端依赖安装完成"
    
    # 构建前端
    npm run build
    
    log "前端构建完成"
}

# 配置服务
setup_service() {
    log "配置系统服务..."
    
    # 创建服务文件
    cat > "/etc/systemd/system/$SERVICE_NAME.service" << EOF
[Unit]
Description=Financial Asset QA System
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$DEPLOY_DIR/backend
Environment=PATH=$DEPLOY_DIR/backend/venv/bin
Environment=PYTHONPATH=$DEPLOY_DIR
ExecStart=$DEPLOY_DIR/backend/venv/bin/python main.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
    
    # 重新加载 systemd
    systemctl daemon-reload
    
    log "服务配置完成"
}

# 启动服务
start_service() {
    log "启动服务..."
    
    systemctl enable "$SERVICE_NAME"
    systemctl start "$SERVICE_NAME"
    
    # 等待服务启动
    sleep 5
    
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        log "服务启动成功"
    else
        error "服务启动失败"
    fi
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    # 等待服务完全启动
    sleep 10
    
    # 检查服务状态
    if ! systemctl is-active --quiet "$SERVICE_NAME"; then
        error "服务未运行"
    fi
    
    # 检查端口
    if ! netstat -tlnp | grep -q ":8000"; then
        error "端口 8000 未监听"
    fi
    
    # 检查健康接口
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        log "健康检查通过"
    else
        error "健康检查失败"
    fi
}

# 日志配置
setup_logging() {
    log "配置日志..."
    
    # 创建日志目录
    mkdir -p "$DEPLOY_DIR/logs"
    
    # 创建日志轮转配置
    cat > "/etc/logrotate.d/$SERVICE_NAME" << EOF
$DEPLOY_DIR/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    notifempty
    create 644 root root
    postrotate
        systemctl reload $SERVICE_NAME > /dev/null 2>&1 || true
    endscript
}
EOF
    
    log "日志配置完成"
}

# 清理旧备份
cleanup_backups() {
    log "清理旧备份..."
    
    # 保留最近 10 个备份
    cd "$BACKUP_DIR"
    ls -t | grep "^$PROJECT_NAME-" | tail -n +11 | xargs -r rm -rf
    
    log "备份清理完成"
}

# 回滚功能
rollback() {
    local backup_name="$1"
    
    if [[ -z "$backup_name" ]]; then
        error "请指定备份名称"
    fi
    
    local backup_path="$BACKUP_DIR/$backup_name"
    
    if [[ ! -d "$backup_path" ]]; then
        error "备份不存在: $backup_path"
    fi
    
    log "回滚到备份: $backup_name"
    
    # 停止服务
    systemctl stop "$SERVICE_NAME"
    
    # 恢复备份
    rm -rf "$DEPLOY_DIR"
    cp -r "$backup_path" "$DEPLOY_DIR"
    
    # 启动服务
    systemctl start "$SERVICE_NAME"
    
    log "回滚完成"
}

# 显示帮助信息
show_help() {
    echo "用法: $0 [选项] [参数]"
    echo ""
    echo "选项:"
    echo "  deploy     部署新版本"
    echo "  rollback   回滚到指定备份"
    echo "  status     显示服务状态"
    echo "  logs       显示服务日志"
    echo "  help       显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 deploy              # 部署新版本"
    echo "  $0 rollback backup123   # 回滚到 backup123"
    echo "  $0 status             # 查看服务状态"
}

# 主函数
main() {
    case "${1:-deploy}" in
        "deploy")
            check_permissions
            backup_current
            deploy_new
            install_dependencies
            setup_service
            setup_logging
            start_service
            health_check
            cleanup_backups
            ;;
        "rollback")
            rollback "$2"
            ;;
        "status")
            systemctl status "$SERVICE_NAME"
            ;;
        "logs")
            journalctl -u "$SERVICE_NAME" -f
            ;;
        "help"|"-h"|"--help")
            show_help
            ;;
        *)
            error "未知选项: $1"
            ;;
    esac
}

# 执行主函数
main "$@" 2>&1 | tee -a "$LOG_FILE"