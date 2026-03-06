# API 文档

Financial Asset QA System RESTful API 接口文档。

## 📡 基础信息

- **基础URL**: `http://localhost:8000`
- **API版本**: v1.2.0
- **数据格式**: JSON
- **字符编码**: UTF-8
- **认证方式**: 无（当前版本）

## 🔗 接口列表

### 1. 健康检查

检查系统运行状态。

#### 请求

```http
GET /health
```

#### 响应

```json
{
  "status": "ok",
  "service": "financial-asset-qa-system",
  "version": "1.2.0",
  "message": "服务运行正常"
}
```

#### 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 服务正常 |

---

### 2. 聊天对话

智能问答接口，支持流式响应和上下文对话。

#### 请求

```http
POST /api/chat
```

**Headers**

| 名称 | 类型 | 必填 | 说明 |
|------|------|------|------|
| Content-Type | string | 是 | application/json |

**Body**

```json
{
  "message": "BABA 最近 7 天涨跌如何？",
  "history": [
    {
      "role": "user",
      "content": "苹果股价怎么样？"
    },
    {
      "role": "assistant", 
      "content": "苹果当前股价为..."
    }
  ],
  "session_id": "optional_session_id"
}
```

**参数说明**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | string | 是 | 用户问题 |
| history | array | 否 | 历史对话记录 |
| session_id | string | 否 | 会话标识符 |

**history 对象结构**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| role | string | 是 | 角色：user/assistant |
| content | string | 是 | 消息内容 |

#### 响应

**流式响应 (Server-Sent Events)**

每个事件块的格式：

```http
data: {"type": "step", "data": "正在检索知识库..."}

data: {"type": "sources", "data": [{"type": "knowledge", "source": "knowledge.md", "snippet": "..."}]}

data: {"type": "token", "data": "根"}

data: {"type": "token", "data": "据"}

data: {"type": "token", "data": "分"}

data: {"type": "token", "data": "析"}

data: {"type": "done"}
```

**事件类型说明**

| 类型 | 说明 |
|------|------|
| route | 路由结果 |
| step | 执行步骤提示 |
| tool_call | 工具调用信息 |
| tool_result | 工具执行结果 |
| source_type | 数据来源类型 |
| sources | 来源信息列表 |
| token | 文本内容片段 |
| error | 错误信息 |
| done | 结束标记 |

**事件数据格式**

**route 事件**
```json
{
  "type": "route",
  "data": {
    "question_type": "market",
    "ticker": "BABA",
    "company_name": "阿里巴巴",
    "time_range": "7d"
  }
}
```

**sources 事件**
```json
{
  "type": "sources",
  "data": [
    {
      "type": "knowledge",
      "source": "stock_analysis.md",
      "section": "技术指标 > K线分析",
      "snippet": "K线图是技术分析的基础工具..."
    },
    {
      "type": "web_search",
      "source": "DuckDuckGo Web Search"
    }
  ]
}
```

**tool_call 事件**
```json
{
  "type": "tool_call",
  "data": {
    "tool": "get_price_history",
    "input": "BABA"
  }
}
```

**error 事件**
```json
{
  "type": "error",
  "data": "Agent 执行失败：网络连接超时"
}
```

#### 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 请求成功 |
| 400 | 请求参数错误 |
| 500 | 服务器内部错误 |

---

### 3. 根路径重定向

重定向到 API 文档。

#### 请求

```http
GET /
```

#### 响应

```json
{
  "message": "欢迎使用 Financial Asset QA System",
  "docs": "/docs",
  "health": "/health"
}
```

---

## 🔐 错误处理

### 错误响应格式

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数验证失败",
    "details": "message 字段不能为空"
  }
}
```

### 错误代码

| 错误代码 | HTTP状态码 | 说明 |
|----------|------------|------|
| VALIDATION_ERROR | 400 | 请求参数验证失败 |
| TOOL_ERROR | 500 | 工具调用失败 |
| MODEL_ERROR | 500 | 模型调用失败 |
| KNOWLEDGE_ERROR | 500 | 知识库检索失败 |
| INTERNAL_ERROR | 500 | 服务器内部错误 |

---

## 🚀 快速开始

### 1. 使用 curl 测试

```bash
# 基础对话测试
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"你好","history":[]}'

# 股票查询测试
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "BABA 股价如何？",
    "history": []
  }'

# 带历史记录的对话
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "继续分析",
    "history": [
      {"role": "user", "content": "BABA 怎么样？"},
      {"role": "assistant", "content": "根据最新数据..."}
    ]
  }'
```

### 2. 使用 JavaScript

```javascript
// 原生 JavaScript 示例
async function chatWithAI(message, history = []) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ message, history })
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let result = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value);
    const lines = chunk.split('\n');

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const event = JSON.parse(line.slice(6));
        
        if (event.type === 'token') {
          result += event.data;
          console.log('当前文本:', result);
        } else if (event.type === 'step') {
          console.log('执行步骤:', event.data);
        } else if (event.type === 'error') {
          console.error('错误:', event.data);
        }
      }
    }
  }

  return result;
}

// 使用示例
chatWithAI('苹果公司股价怎么样？')
  .then(response => console.log('最终回答:', response))
  .catch(error => console.error('请求失败:', error));
```

### 3. 使用 Python

```python
import requests
import json

def chat_with_ai(message, history=None):
    """与 AI 对话"""
    if history is None:
        history = []
    
    url = "http://localhost:8000/api/chat"
    payload = {
        "message": message,
        "history": history
    }
    
    try:
        response = requests.post(url, json=payload, stream=True)
        response.raise_for_status()
        
        result = ""
        for line in response.iter_lines():
            if line.startswith(b'data: '):
                event = json.loads(line.decode('utf-8')[6:])
                
                if event['type'] == 'token':
                    result += event['data']
                elif event['type'] == 'step':
                    print(f"步骤: {event['data']}")
                elif event['type'] == 'error':
                    print(f"错误: {event['data']}")
        
        return result
        
    except requests.exceptions.RequestException as e:
        print(f"请求失败: {e}")
        return None

# 使用示例
if __name__ == "__main__":
    response = chat_with_ai("特斯拉股票值得投资吗？")
    if response:
        print(f"AI 回答: {response}")
```

---

## 📝 开发者工具

### 1. Swagger UI

访问 `http://localhost:8000/docs` 获取交互式 API 文档。

功能：
- 在线测试 API
- 查看请求/响应模式
- 生成代码示例

### 2. ReDoc

访问 `http://localhost:8000/redoc` 获取简洁的 API 文档。

### 3. OpenAPI 规范

访问 `http://localhost:8000/openapi.json` 获取完整的 OpenAPI 规范。

---

## 🔒 安全考虑

### 1. 输入验证

- 所有输入参数都会进行类型验证
- 恶意输入会被拒绝
- 支持输入长度限制

### 2. 速率限制

当前版本未实现，生产环境建议配置：
- 每分钟最多 10 次请求
- 每小时最多 100 次请求

### 3. 数据隐私

- 不存储用户对话记录
- API 密钥安全存储
- 支持请求加密传输

---

## 📊 性能指标

### 响应时间

| 操作类型 | 平均响应时间 | 95% 分位 |
|----------|------------|----------|
| 简单问答 | 2-3 秒 | 5 秒 |
| 股票查询 | 3-5 秒 | 8 秒 |
| 复杂分析 | 5-10 秒 | 15 秒 |

### 并发限制

- 最大并发连接: 100
- 单会话最大长度: 50 轮对话
- 单消息最大长度: 1000 字符

---

## 🔄 版本更新

### v1.2.0 (当前)
- ✅ 新增 Agent 工具调用
- ✅ 优化流式响应
- ✅ 增强错误处理
- ✅ 改进日志系统

### v1.1.0
- ✅ 添加 Web 搜索功能
- ✅ 支持多轮对话
- ✅ 优化知识库检索

### v1.0.0
- ✅ 基础 RAG 问答功能
- ✅ 股票数据查询
- ✅ API 基础框架

---

如有 API 使用问题，请查看 [开发指南](DEVELOPMENT.md) 或提交 [Issue](../../issues)。