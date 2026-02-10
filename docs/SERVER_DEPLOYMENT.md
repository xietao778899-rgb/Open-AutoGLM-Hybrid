# AutoGLM API Server 部署指南

## 概述

AutoGLM API Server 是一个中心化的 API 代理服务器，用于：
- **安全管理 AI API Key** — Key 存储在服务端，客户端无需持有
- **设备认证管理** — 通过设备令牌控制访问权限
- **API 使用统计** — 记录每个设备的 API 调用量
- **任务管理** — 记录和追踪自动化任务

### 架构图

```
┌──────────────┐    设备令牌     ┌──────────────────┐    API Key    ┌─────────────┐
│   手机客户端   │ ─────────────→ │ AutoGLM API Server │ ──────────→ │   AI API     │
│  (Termux)     │ ← AI 响应 ──── │   (你的服务器)      │ ← 响应 ──── │ (GRS AI等)   │
└──────┬───────┘                 └──────────────────┘              └─────────────┘
       │
       │ localhost:8080
       ▼
┌──────────────┐
│ AutoGLM Helper│
│  (Android App)│
└──────────────┘
```

## 快速开始

### 1. 环境要求

- Python 3.8+
- 一台有公网 IP 或局域网可达的服务器（Linux/Windows/macOS）

### 2. 安装

```bash
# 进入 server 目录
cd server

# 安装依赖
pip install -r requirements.txt

# 创建配置文件
cp .env.example .env
```

### 3. 配置

编辑 `.env` 文件：

```env
# 必填：AI API Key（这是核心，从此 Key 不再存储在手机上）
AI_API_KEY=your_actual_api_key_here

# 必填：管理员令牌（用于注册设备等管理操作）
ADMIN_TOKEN=your_secure_admin_token

# 必填：JWT 密钥（随机字符串）
JWT_SECRET_KEY=a-random-secret-string-change-this

# 可选：AI API 配置
AI_API_BASE_URL=https://api.grsai.com/v1
AI_API_MODEL=gpt-4-vision-preview

# 可选：服务器端口（默认 9000）
SERVER_PORT=9000
```

### 4. 启动

**Linux/macOS:**
```bash
chmod +x start.sh
./start.sh
```

**Windows:**
```
双击 start.bat
```

**或直接运行:**
```bash
python main.py
```

启动成功后可以看到：
```
AutoGLM API Server 启动中...
数据库初始化完成
AI API 已配置: https://api.grsai.com/v1
服务器地址: http://0.0.0.0:9000
API 文档: http://0.0.0.0:9000/docs
```

### 5. 注册设备

使用管理员 CLI 工具：

```bash
# 注册一台新设备
python admin_cli.py register \
  --name "我的手机" \
  --server http://localhost:9000 \
  --admin-token your_secure_admin_token
```

输出：
```
===== 设备注册成功 =====
  设备名称: 我的手机
  设备 ID: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
  设备令牌: aglm_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

  ⚠️  请妥善保管设备令牌，它只会显示一次！
```

也可以使用 curl：

```bash
curl -X POST http://localhost:9000/api/v1/devices/register \
  -H "Authorization: Bearer your_secure_admin_token" \
  -H "Content-Type: application/json" \
  -d '{"name": "我的手机", "platform": "android"}'
```

### 6. 在手机上配置

在 Termux 中运行部署脚本时，选择 **服务端模式**：

```
请选择运行模式
  1) 服务端模式 (推荐)
  2) 本地模式 (传统)
请选择 (1/2): 1

服务端地址: http://your-server-ip:9000
设备令牌: aglm_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

或手动配置环境变量：

```bash
export AUTOGLM_SERVER_URL="http://your-server-ip:9000"
export AUTOGLM_DEVICE_TOKEN="aglm_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
```

## API 文档

启动服务后访问 Swagger UI：`http://your-server:9000/docs`

### 主要接口

| 接口 | 方法 | 说明 | 认证 |
|------|------|------|------|
| `/health` | GET | 健康检查 | 无 |
| `/api/v1/config` | GET | 获取客户端配置 | 无 |
| `/api/v1/devices/register` | POST | 注册设备 | 管理员 |
| `/api/v1/devices/` | GET | 列出所有设备 | 管理员 |
| `/api/v1/devices/me` | GET | 获取当前设备信息 | 设备令牌 |
| `/api/v1/ai/chat/completions` | POST | AI 聊天补全（代理） | 设备令牌 |
| `/api/v1/ai/simple` | POST | 简化 AI 调用 | 设备令牌 |
| `/api/v1/ai/models` | GET | 获取可用模型 | 设备令牌 |
| `/api/v1/ai/usage` | GET | API 使用统计 | 设备令牌 |
| `/api/v1/tasks/` | POST | 创建任务 | 设备令牌 |
| `/api/v1/tasks/` | GET | 列出任务 | 设备令牌 |
| `/api/v1/tasks/{id}` | GET | 获取任务详情 | 设备令牌 |
| `/api/v1/tasks/{id}` | PUT | 更新任务状态 | 设备令牌 |

### 认证方式

所有需要认证的接口，在请求头中添加：

```
Authorization: Bearer <token>
```

- **管理员接口**: 使用 `.env` 中的 `ADMIN_TOKEN`
- **设备接口**: 使用注册设备时返回的 `device_token`

### AI 代理接口示例

**OpenAI 兼容格式:**

```bash
curl -X POST http://your-server:9000/api/v1/ai/chat/completions \
  -H "Authorization: Bearer aglm_your_device_token" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "你好"}
    ],
    "temperature": 0.7
  }'
```

**简化调用（含截图）:**

```bash
curl -X POST http://your-server:9000/api/v1/ai/simple \
  -H "Authorization: Bearer aglm_your_device_token" \
  -H "Content-Type: application/json" \
  -d '{
    "instruction": "点击屏幕上的搜索按钮",
    "screenshot_base64": "<base64_encoded_image>"
  }'
```

## 管理员 CLI 工具

```bash
# 查看服务端状态
python admin_cli.py status --server http://localhost:9000

# 注册设备
python admin_cli.py register --name "手机A" --server http://localhost:9000 --admin-token xxx

# 列出所有设备
python admin_cli.py list-devices --server http://localhost:9000 --admin-token xxx

# 删除设备
python admin_cli.py delete-device --id <device_id> --server http://localhost:9000 --admin-token xxx
```

## 生产部署建议

### 使用 systemd（Linux）

创建 `/etc/systemd/system/autoglm-server.service`：

```ini
[Unit]
Description=AutoGLM API Server
After=network.target

[Service]
Type=simple
User=autoglm
WorkingDirectory=/opt/autoglm/server
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable autoglm-server
sudo systemctl start autoglm-server
```

### 使用 Nginx 反向代理

```nginx
server {
    listen 443 ssl;
    server_name autoglm.your-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # SSE 支持（流式响应）
        proxy_buffering off;
        proxy_cache off;
    }
}
```

### 使用 Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 9000
CMD ["python", "main.py"]
```

```bash
docker build -t autoglm-server .
docker run -d --name autoglm-server -p 9000:9000 --env-file .env autoglm-server
```

## 安全建议

1. **修改默认令牌** — 务必修改 `ADMIN_TOKEN` 和 `JWT_SECRET_KEY`
2. **使用 HTTPS** — 生产环境请配置 SSL/TLS
3. **限制网络访问** — 使用防火墙限制服务端口访问
4. **定期轮换 Token** — 定期注册新设备令牌并删除旧的
5. **监控日志** — 关注异常的 API 调用量
