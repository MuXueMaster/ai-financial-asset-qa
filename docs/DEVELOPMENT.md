# 开发指南

本文档提供 Financial Asset QA System 的详细开发指南。

## 🏗️ 开发环境搭建

### 必需软件

- **Python**: 3.11+ (推荐使用 Miniconda)
- **Node.js**: 18.0+
- **Git**: 版本控制
- **VS Code**: 推荐 IDE (可选)

### IDE 配置

推荐安装以下 VS Code 扩展：
- Python
- Vue Language Features (Volar)
- TypeScript Vue Plugin (Volar)
- Prettier
- ESLint

## 📁 代码结构详解

### 后端架构

#### 1. API 层 (`backend/api/`)
- `chat.py`: 聊天接口，处理 SSE 流式响应
- 遵循 RESTful 设计原则
- 统一异常处理和响应格式

#### 2. 核心业务层 (`backend/core/`)
- `router.py`: 智能路由，问题分类和参数提取
- `agent.py`: Agent 执行引擎，工具调用和结果分析
- `rag_chain.py`: RAG 检索链，知识检索+Web搜索+LLM生成

#### 3. 工具层 (`backend/tools/`)
- `market_tools.py`: 市场数据工具 (yfinance)
- `search_tools.py`: 搜索工具 (DuckDuckGo)
- 使用 `@tool` 装饰器，兼容 LangChain

#### 4. 知识库 (`backend/knowledge/`)
- `loader.py`: 文档加载和分块
- `vectorstore.py`: ChromaDB 向量存储管理

#### 5. 工具模块 (`backend/utils/`)
- `logger.py`: 统一日志管理
- `cache.py`: 内存缓存实现
- `exceptions.py`: 自定义异常类

### 前端架构

#### 1. 组件结构 (`frontend/src/components/`)
```
components/
├── ChatWindow.vue      # 主聊天界面
├── InputBar.vue        # 输入框组件
├── MessageBubble.vue   # 消息气泡
├── SourceBadge.vue     # 来源标签
└── HelloWorld.vue      # 示例组件
```

#### 2. 状态管理 (`frontend/src/stores/`)
- `chat.ts`: 聊天状态，消息历史和加载状态
- 使用 Pinia 进行状态管理

#### 3. 组合函数 (`frontend/src/composables/`)
- `useChat.ts`: 聊天逻辑，SSE 流处理
- 可复用的业务逻辑

## 🔧 开发工作流

### 1. 功能开发流程

```bash
# 1. 创建功能分支
git checkout -b feature/新功能名称

# 2. 开发环境配置
conda activate finasset-qa

# 3. 启动开发服务
# 后端终端
cd backend && python main.py

# 前端终端
cd frontend && npm run dev
```

### 2. 代码提交规范

使用约定式提交格式：

```bash
# 功能提交
git commit -m "feat: 添加股票基本面分析工具"

# 修复提交
git commit -m "fix: 修复缓存TTL配置问题"

# 文档提交
git commit -m "docs: 更新API文档"

# 样式提交
git commit -m "style: 统一代码格式"

# 重构提交
git commit -m "refactor: 优化向量存储模块"
```

### 3. 代码审查清单

#### Python 代码
- [ ] 遵循 PEP 8 规范
- [ ] 添加类型注解
- [ ] 编写文档字符串
- [ ] 处理异常情况
- [ ] 添加日志记录
- [ ] 编写单元测试

#### TypeScript/Vue 代码
- [ ] 使用 TypeScript 类型注解
- [ ] 组件 props 验证
- [ ] 错误处理
- [ ] 性能优化 (避免不必要的重渲染)

## 🧪 测试

### 单元测试

```bash
# 后端测试
cd backend
pytest tests/ -v

# 前端测试
cd frontend
npm run test
```

### 集成测试

```bash
# API 测试
cd tests
python test_api.py

# 端到端测试
cd frontend
npm run test:e2e
```

### 手动测试

1. **功能测试**
   ```python
   # 测试 Agent 工具调用
   from backend.core.agent import run_market_agent
   from backend.core.router import RouteResult
   
   route = RouteResult(
       question_type="market",
       ticker="BABA", 
       company_name="阿里巴巴",
       time_range="7d"
   )
   
   async for chunk in run_market_agent("BABA 最近 7 天涨跌如何？", route, []):
       print(chunk)
   ```

2. **API 测试**
   ```bash
   curl -X POST http://localhost:8000/api/chat \
     -H "Content-Type: application/json" \
     -d '{"message":"测试","history":[]}'
   ```

## 📝 添加新功能

### 1. 添加新工具

1. 创建工具文件 `backend/tools/new_tool.py`:
   ```python
   from langchain_core.tools import tool
   from utils.logger import get_logger
   
   logger = get_logger(__name__)
   
   @tool
   def my_tool(parameter: str) -> str:
       """工具描述"""
       try:
           logger.info(f"执行工具: {parameter}")
           # 工具逻辑
           result = "处理结果"
           return result
       except Exception as e:
           logger.error(f"工具执行失败: {e}")
           raise
   ```

2. 在 Agent 中注册工具:
   ```python
   # backend/core/agent.py
   from tools.new_tool import my_tool
   ```

### 2. 扩展知识库

1. 添加 Markdown 文档到 `data/knowledge_base/`
2. 使用标准格式：
   ```markdown
   # 主标题
   
   ## 子标题
   
   内容描述...
   
   ### 详细说明
   
   更多细节...
   ```

3. 重启后端自动索引

### 3. 添加新的 API 端点

1. 在 `backend/api/` 创建新路由文件
2. 定义 Pydantic 模型
3. 实现处理函数
4. 在 `main.py` 中注册路由

## 🐛 调试技巧

### 1. 后端调试

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 使用调试断点
import pdb; pdb.set_trace()
```

### 2. 前端调试

```typescript
// Vue DevTools
// 在组件中添加调试信息
console.log('Debug:', data)

// VS Code 调试配置
// .vscode/launch.json
{
  "type": "node",
  "request": "launch",
  "name": "Debug Vue App",
  "program": "${workspaceFolder}/frontend/node_modules/.bin/vite",
  "args": ["--mode", "development"]
}
```

### 3. 常见调试场景

**Agent 工具调用失败**
```python
# 检查工具导入
from tools.market_tools import _get_stock_price_raw

# 单独测试工具
result = _get_stock_price_raw("BABA")
print(result)
```

**向量检索结果异常**
```python
# 检查向量库状态
from knowledge.vectorstore import get_collection_count
count = get_collection_count()
print(f"文档数量: {count}")
```

## 🚀 部署

### 1. 开发环境部署

```bash
# 使用脚本
./scripts/deploy-dev.sh

# 手动部署
conda activate finasset-qa
cd backend && python main.py
```

### 2. 生产环境部署

```bash
# Docker 部署
docker build -t finasset-qa .
docker run -p 8000:8000 finasset-qa

# 云服务部署
# 参考 docs/DEPLOYMENT.md
```

### 3. 环境变量配置

生产环境必需的环境变量：
```env
# 必需
OPENAI_API_KEY=your_production_key
DEBUG=false

# 推荐
LOG_LEVEL=WARNING
ENABLE_CACHE=true
CACHE_TTL=3600
```

## 📊 性能优化

### 1. 后端优化

- **缓存策略**: 启用 Redis 缓存热点数据
- **异步处理**: 使用 asyncio 并发处理请求
- **数据库优化**: 调整 ChromaDB 配置参数
- **模型选择**: 根据场景选择合适的模型

### 2. 前端优化

- **组件懒加载**: 减少初始包大小
- **虚拟滚动**: 处理大量消息列表
- **防抖处理**: 避免频繁的 API 调用
- **缓存策略**: 缓存常用的 API 响应

## 🔄 代码维护

### 1. 定期任务

- **依赖更新**: 每月检查包依赖更新
- **安全扫描**: 定期进行安全漏洞扫描
- **性能测试**: 监控响应时间和错误率
- **文档更新**: 保持文档与代码同步

### 2. 版本管理

使用语义化版本控制：
- `MAJOR.MINOR.PATCH`
- 主版本号：不兼容的API修改
- 次版本号：向下兼容的功能性新增
- 修订号：向下兼容的问题修正

## 📚 学习资源

### LangChain 相关
- [LangChain 官方文档](https://python.langchain.com/docs/)
- [LangChain GitHub](https://github.com/langchain-ai/langchain)

### Vue.js 相关
- [Vue.js 官方文档](https://vuejs.org/)
- [Composition API 手册](https://vuejs.org/guide/extras/composition-api-faq.html)

### 金融数据
- [Yahoo Finance API](https://pypi.org/project/yfinance/)
- [金融指标说明](https://www.investopedia.com/)

---

如有开发相关问题，请查阅项目 [Wiki](../../wiki) 或提交 [Issue](../../issues)。