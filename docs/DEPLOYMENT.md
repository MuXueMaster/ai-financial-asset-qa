# 部署指南

本文档提供 Financial Asset QA System 的详细部署指南。

## 📋 部署前检查

### 系统要求

**最低配置**
- CPU: 2 核心
- 内存: 4GB RAM
- 存储: 10GB 可用空间
- 网络: 稳定的互联网连接

**推荐配置**
- CPU: 4+ 核心
- 内存: 8GB+ RAM
- 存储: 20GB+ SSD
- 网络: 高速宽带

### 依赖检查

```bash
# Python 版本检查
python --version  # 需要 3.11+

# Node.js 版本检查
node --version    # 需要 18+

# 环境检查
conda list | grep python
npm list -g
```

## 🐳 Docker 部署 (推荐)

### 1. 构建 Docker 镜像

```dockerfile
# Dockerfile
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY backend/ ./backend/
COPY frontend/ ./frontend/

# 构建前端
WORKDIR /app/frontend
RUN npm install && npm run build

# 设置环境变量
ENV PYTHONPATH=/app
ENV HOST=0.0.0.0
ENV PORT=8000

# 暴露端口
EXPOSE 8000

# 启动命令
WORKDIR /app/backend
CMD ["python", "main.py"]
```

```bash
# 构建镜像
docker build -t finasset-qa:latest .

# 运行容器
docker run -d \
  --name finasset-qa \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your_api_key \
  -e OPENAI_BASE_URL=https://api.openai.com/v1 \
  -v $(pwd)/data:/app/data \
  finasset-qa:latest
```

### 2. Docker Compose 部署

```yaml
# docker-compose.yml
version: '3.8'

services:
  finasset-qa:
    build: .
    ports:
      - "8000:8000"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - OPENAI_BASE_URL=${OPENAI_BASE_URL:-https://api.openai.com/v1}
      - DEBUG=false
      - LOG_LEVEL=INFO
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    restart: unless-stopped

volumes:
  redis_data:
```

```bash
# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f finasset-qa

# 停止服务
docker-compose down
```

## ☁️ 云服务部署

### 1. AWS 部署

#### 使用 EC2

```bash
# 1. 创建 EC2 实例
aws ec2 run-instances \
  --image-id ami-0abcdef1234567890 \
  --instance-type t3.medium \
  --key-name your-key-pair \
  --security-group-ids sg-903004f8 \
  --subnet-id subnet-6e7f829e

# 2. 连接实例并部署
ssh -i your-key-pair.pem ec2-user@your-ec2-ip

# 3. 安装 Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker ec2-user

# 4. 部署应用
git clone https://github.com/your-repo/finasset-qa.git
cd finasset-qa
docker-compose up -d
```

#### 使用 ECS

```json
{
  "family": "finasset-qa",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::account:role/ecsTaskExecutionRole",
  "containerDefinitions": [
    {
      "name": "finasset-qa",
      "image": "your-ecr-repo/finasset-qa:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "OPENAI_API_KEY",
          "value": "your_api_key"
        }
      ]
    }
  ]
}
```

### 2. Google Cloud 部署

#### 使用 Cloud Run

```bash
# 1. 构建和推送镜像
gcloud builds submit --tag gcr.io/PROJECT-ID/finasset-qa

# 2. 部署 Cloud Run 服务
gcloud run deploy finasset-qa \
  --image gcr.io/PROJECT-ID/finasset-qa \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars OPENAI_API_KEY=your_api_key
```

#### 使用 GKE

```yaml
# k8s-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: finasset-qa
spec:
  replicas: 3
  selector:
    matchLabels:
      app: finasset-qa
  template:
    metadata:
      labels:
        app: finasset-qa
    spec:
      containers:
      - name: finasset-qa
        image: gcr.io/PROJECT-ID/finasset-qa:latest
        ports:
        - containerPort: 8000
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: app-secrets
              key: openai-api-key
---
apiVersion: v1
kind: Service
metadata:
  name: finasset-qa-service
spec:
  selector:
    app: finasset-qa
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
```

### 3. Azure 部署

#### 使用 Container Instances

```bash
# 创建资源组
az group create --name finasset-qa-rg --location eastus

# 部署容器
az container create \
  --resource-group finasset-qa-rg \
  --name finasset-qa \
  --image your-registry/finasset-qa:latest \
  --cpu 2 \
  --memory 4 \
  --ports 8000 \
  --environment-variables OPENAI_API_KEY=your_api_key
```

## 🖥️ 服务器部署

### 1. Ubuntu/Debian 部署

```bash
# 1. 更新系统
sudo apt update && sudo apt upgrade -y

# 2. 安装依赖
sudo apt install -y python3.11 python3.11-venv python3-pip nodejs npm nginx

# 3. 创建应用用户
sudo useradd -m -s /bin/bash finasset
sudo su - finasset

# 4. 克隆代码
git clone https://github.com/your-repo/finasset-qa.git
cd finasset-qa

# 5. 设置 Python 环境
python3.11 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# 6. 构建前端
cd frontend
npm install
npm run build
cd ..

# 7. 配置环境变量
cp backend/config/.env.example backend/.env
# 编辑 .env 文件，填入实际配置

# 8. 创建系统服务
sudo tee /etc/systemd/system/finasset-qa.service > /dev/null <<EOF
[Unit]
Description=Financial Asset QA System
After=network.target

[Service]
Type=simple
User=finasset
WorkingDirectory=/home/finasset/finasset-qa
Environment=PATH=/home/finasset/finasset-qa/venv/bin
ExecStart=/home/finasset/finasset-qa/venv/bin/python backend/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 9. 启动服务
sudo systemctl daemon-reload
sudo systemctl enable finasset-qa
sudo systemctl start finasset-qa

# 10. 配置 Nginx
sudo tee /etc/nginx/sites-available/finasset-qa > /dev/null <<EOF
server {
    listen 80;
    server_name your-domain.com;

    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location / {
        root /home/finasset/finasset-qa/frontend/dist;
        try_files \$uri \$uri/ /index.html;
    }
}
EOF

sudo ln -s /etc/nginx/sites-available/finasset-qa /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### 2. CentOS/RHEL 部署

```bash
# 1. 安装 EPEL 仓库
sudo yum install -y epel-release

# 2. 安装依赖
sudo yum install -y python3.11 python3-pip nodejs nginx

# 3. 配置防火墙
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload

# 其余步骤与 Ubuntu 类似
```

## 🔄 CI/CD 部署

### 1. GitHub Actions

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt
      - name: Run tests
        run: |
          python -m pytest tests/

  deploy:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to server
        uses: appleboy/ssh-action@v0.1.5
        with:
          host: ${{ secrets.HOST }}
          username: ${{ secrets.USERNAME }}
          key: ${{ secrets.SSH_KEY }}
          script: |
            cd /path/to/app
            git pull origin main
            docker-compose down
            docker-compose up -d --build
```

### 2. GitLab CI/CD

```yaml
# .gitlab-ci.yml
stages:
  - test
  - build
  - deploy

test:
  stage: test
  image: python:3.11
  script:
    - pip install -r backend/requirements.txt
    - python -m pytest tests/

build:
  stage: build
  image: docker:20.10.16
  script:
    - docker build -t $CI_REGISTRY_IMAGE:$CI_COMMIT_SHA .
    - docker push $CI_REGISTRY_IMAGE:$CI_COMMIT_SHA

deploy:
  stage: deploy
  image: alpine:latest
  script:
    - apk add --no-cache openssh-client
    - ssh -i $SSH_KEY $SERVER_USER@$SERVER_IP "cd /app && docker-compose pull && docker-compose up -d"
  only:
    - main
```

## 📊 监控和日志

### 1. 应用监控

```yaml
# docker-compose.monitoring.yml
version: '3.8'

services:
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml

  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana_data:/var/lib/grafana

volumes:
  grafana_data:
```

### 2. 日志管理

```python
# 生产环境日志配置
import logging
from logging.handlers import RotatingFileHandler

def setup_production_logging():
    """配置生产环境日志"""
    logger = logging.getLogger('finasset_qa')
    logger.setLevel(logging.INFO)
    
    # 文件处理器（每日轮转）
    file_handler = RotatingFileHandler(
        'logs/app.log',
        maxBytes=100*1024*1024,  # 100MB
        backupCount=5
    )
    file_handler.setFormatter(
        logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    
    logger.addHandler(file_handler)
    return logger
```

### 3. 健康检查

```python
# backend/monitoring/health.py
from fastapi import APIRouter
import psutil
import time

router = APIRouter()

@router.get("/health/detailed")
async def detailed_health():
    """详细健康检查"""
    return {
        "status": "ok",
        "timestamp": time.time(),
        "cpu_percent": psutil.cpu_percent(),
        "memory_percent": psutil.virtual_memory().percent,
        "disk_usage": psutil.disk_usage('/').percent,
        "uptime": time.time() - start_time
    }
```

## 🔒 安全配置

### 1. 环境变量安全

```bash
# 使用环境变量文件
# .env.production
OPENAI_API_KEY=${OPENAI_API_KEY}
DB_PASSWORD=${DB_PASSWORD}

# 在部署时注入实际值
export OPENAI_API_KEY="sk-proj-..."
```

### 2. HTTPS 配置

```nginx
# Let's Encrypt 证书配置
server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    location /api/ {
        proxy_pass http://localhost:8000;
        # 安全头
        proxy_set_header X-Content-Type-Options nosniff;
        proxy_set_header X-Frame-Options DENY;
        proxy_set_header X-XSS-Protection "1; mode=block";
    }
}
```

### 3. 访问控制

```python
# 速率限制
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/api/chat")
@limiter.limit("10/minute")
async def chat_endpoint(request: ChatRequest):
    # 处理逻辑
    pass
```

## 🚨 故障排除

### 常见部署问题

1. **容器启动失败**
   ```bash
   # 检查容器日志
   docker logs finasset-qa
   
   # 进入容器调试
   docker exec -it finasset-qa /bin/bash
   ```

2. **服务无法访问**
   ```bash
   # 检查端口占用
   netstat -tlnp | grep 8000
   
   # 检查防火墙
   sudo ufw status
   ```

3. **内存不足**
   ```bash
   # 检查内存使用
   free -h
   
   # 调整容器内存限制
   docker run --memory=4g finasset-qa
   ```

### 性能优化

1. **数据库优化**
   - 调整 ChromaDB 配置参数
   - 使用 SSD 存储
   - 设置适当的缓存大小

2. **模型优化**
   - 使用模型量化
   - 实现模型缓存
   - 考虑使用本地模型

3. **网络优化**
   - 使用 CDN 加速前端资源
   - 启用 gzip 压缩
   - 配置 HTTP/2

---

如有部署问题，请提交 [Issue](../../issues) 或查看 [FAQ](../../wiki/FAQ)。