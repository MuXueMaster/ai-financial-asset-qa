---
name: financial-asset-qa-system
overview: 从零构建一个基于大模型的全栈金融资产问答系统，包含 Vue3+TypeScript 前端、Python FastAPI 后端、OpenAI LLM 集成、ChromaDB 向量检索和 Yahoo Finance 市场数据接入。
design:
  architecture:
    framework: vue
    component: shadcn
  styleKeywords:
    - FinTech Dark Theme
    - Deep Navy Background
    - Tech Blue Accent
    - Card-based Layout
    - Markdown Rendering
    - Streaming Animation
    - Two-column Layout
  fontSystem:
    fontFamily: Inter
    heading:
      size: 20px
      weight: 600
    subheading:
      size: 15px
      weight: 500
    body:
      size: 14px
      weight: 400
  colorSystem:
    primary:
      - "#3B82F6"
      - "#2563EB"
      - "#60A5FA"
    background:
      - "#0D1321"
      - "#141B27"
      - "#1A2234"
      - "#0F1623"
    text:
      - "#F1F5F9"
      - "#94A3B8"
      - "#CBD5E1"
    functional:
      - "#10B981"
      - "#EF4444"
      - "#F59E0B"
      - "#8B5CF6"
todos:
  - id: backend-foundation
    content: 搭建 FastAPI 后端基础：main.py、config.py、requirements.txt、.env.example，配置 CORS 和 SSE 端点框架
    status: completed
  - id: market-tools
    content: 实现市场数据工具层：market_tools.py（yfinance 封装）和 search_tools.py（DuckDuckGo），并编写 Agent Prompt
    status: completed
    dependencies:
      - backend-foundation
  - id: rag-knowledge
    content: 构建 RAG 知识库：编写金融知识文档、vectorstore.py（ChromaDB）、loader.py 文档分块，实现 rag_chain.py
    status: completed
    dependencies:
      - backend-foundation
  - id: agent-router
    content: 实现核心智能层：router.py（LLM 问题分类）和 agent.py（LangChain ReAct Agent），完成 /api/chat SSE 流式接口
    status: completed
    dependencies:
      - market-tools
      - rag-knowledge
  - id: frontend-build
    content: 构建 Vue 3 前端：项目初始化、Pinia store、SSE composable、ChatWindow/MessageBubble/InputBar 组件，实现完整对话 UI
    status: completed
    dependencies:
      - agent-router
  - id: readme-update
    content: 更新 README.md：补充系统架构图（Mermaid）、技术选型说明、Prompt 设计思路、数据来源说明、优化与扩展思考
    status: completed
    dependencies:
      - frontend-build
---

## 用户需求

构建一个基于大模型的**全栈金融资产问答系统**，从零开始搭建，项目目录 `d:/VSWork/financial-asset-qa-system/`。

## 产品概述

系统面向金融资产分析场景，支持两类核心问答：资产行情问答（实时数据驱动）和金融知识问答（RAG 检索驱动）。后端通过智能路由判断问题类型，分别调用市场 API 或知识库，最终由 LLM 整合输出结构化、专业、数据驱动的回答。前端提供可交互的对话界面。

## 核心功能

### 1. 资产行情问答

- 调用 Yahoo Finance（yfinance）获取实时/近期股票价格数据
- 计算 7 日、30 日涨跌幅，识别趋势（上涨/下跌/震荡）
- 分析可能影响因素（财报、宏观事件、相关新闻）
- 使用 Agent 工具调用框架，区分"客观数据"与"分析性描述"，减少 hallucination

### 2. 金融知识问答（RAG）

- 内置小型金融知识库（常用概念、术语、财务指标解释）
- 文档分块、向量化存入 ChromaDB
- 用户提问时向量检索相关文档片段
- 结合 Web Search 补充实时信息，由 LLM 综合生成回答

### 3. 智能查询路由

- LLM 分类器判断：行情类 → 市场 API 链路，知识类 → RAG 链路
- 支持混合型问题（如"某股近期大涨，其 PE 是否合理"）

### 4. 前端对话界面

- 聊天对话式交互，支持 Markdown 渲染（含表格、代码块）
- 区分展示数据来源标签（Market API / RAG / Web Search）
- 会话历史管理，支持多轮对话上下文

### 5. 交付文档

- README 含系统架构图、技术选型说明、Prompt 设计思路、数据来源说明、优化与扩展思考

## 技术栈

| 层级 | 技术选型 |
| --- | --- |
| 前端 | Vue 3 + TypeScript + Vite + TailwindCSS + shadcn-vue |
| 后端 | Python 3.11 + FastAPI + Uvicorn |
| LLM | OpenAI GPT-4o（Function Calling / Tool Use） |
| Agent框架 | LangChain（工具编排、ReAct Agent） |
| 向量数据库 | ChromaDB（本地持久化） |
| Embedding | OpenAI text-embedding-3-small |
| 市场数据 | yfinance（Yahoo Finance） |
| Web Search | DuckDuckGo Search（langchain-community） |
| 文档处理 | LangChain TextSplitter |


---

## 实现方案

### 整体策略

采用**路由 + Agent 双轨架构**：前端发起对话请求 → 后端 LLM 路由器分类问题 → 行情类走 ReAct Agent（工具调用 yfinance + 新闻搜索）→ 知识类走 RAG 链（ChromaDB 向量检索 + Web Search 补充）→ LLM 汇总生成结构化回答 → 流式 SSE 返回前端。

### 关键技术决策

1. **LangChain ReAct Agent 用于行情问答**：让 LLM 自主决策调用哪些工具（获取价格、计算涨跌、搜索新闻），比固定管道更灵活，且工具返回的真实数据作为上下文注入，有效抑制 hallucination。

2. **ChromaDB 本地持久化**：零依赖部署，知识库预置金融术语/概念文档，启动时一次性 upsert，避免重复向量化。

3. **流式输出（SSE）**：LLM 生成过程中逐 token 推送，提升感知响应速度，前端使用 EventSource 接收。

4. **OpenAI Function Calling 定义工具**：`get_stock_price`、`get_price_history`、`calculate_change`、`search_news`，让 Agent 按需组合，输出严格区分数据源标签。

5. **路由策略**：用轻量 LLM 调用（gpt-4o-mini）做问题分类，降低分类成本；主回答使用 gpt-4o 保证质量。

### 性能与可靠性

- yfinance 请求加本地缓存（TTL 5分钟），避免重复网络请求
- ChromaDB collection 启动时懒加载，仅在首次 RAG 查询时初始化
- Agent 最大迭代步数限制（max_iterations=8），防止无限循环
- 所有外部 API 调用加 try/except，降级返回友好错误信息

---

## 架构设计

```mermaid
graph TB
    User["用户浏览器\nVue 3 前端"] -->|HTTP / SSE| API["FastAPI 后端\n/api/chat"]

    API --> Router["LLM 路由器\ngpt-4o-mini\n问题分类"]

    Router -->|行情类| Agent["ReAct Agent\ngpt-4o + LangChain"]
    Router -->|知识类| RAG["RAG 链\nChromaDB + Web Search"]
    Router -->|混合类| Agent

    Agent --> T1["Tool: get_stock_price\nyfinance"]
    Agent --> T2["Tool: get_price_history\nyfinance"]
    Agent --> T3["Tool: search_news\nDuckDuckGo"]

    RAG --> VDB["ChromaDB\n本地向量库"]
    RAG --> WS["Web Search\nDuckDuckGo"]

    T1 & T2 & T3 --> Agent
    VDB & WS --> RAG

    Agent -->|结构化回答| API
    RAG -->|结构化回答| API
    API -->|SSE 流式| User
```

---

## 目录结构

```
financial-asset-qa-system/
├── backend/
│   ├── main.py                     # [NEW] FastAPI 应用入口，挂载路由，配置 CORS
│   ├── config.py                   # [NEW] 配置管理，读取 .env（OPENAI_API_KEY 等）
│   ├── requirements.txt            # [NEW] Python 依赖清单
│   ├── .env.example                # [NEW] 环境变量模板
│   ├── api/
│   │   └── chat.py                 # [NEW] /api/chat SSE 端点，接收用户消息，调度路由器，流式返回
│   ├── core/
│   │   ├── router.py               # [NEW] LLM 路由器，gpt-4o-mini 分类 question_type
│   │   ├── agent.py                # [NEW] ReAct Agent 定义，绑定工具列表，处理行情类问题
│   │   └── rag_chain.py            # [NEW] RAG 链，ChromaDB 检索 + Web Search + LLM 汇总
│   ├── tools/
│   │   ├── market_tools.py         # [NEW] yfinance 封装工具：get_stock_price / get_price_history / calculate_change
│   │   └── search_tools.py         # [NEW] DuckDuckGo 封装工具：search_news / web_search
│   ├── knowledge/
│   │   ├── vectorstore.py          # [NEW] ChromaDB 初始化、文档 upsert、相似度查询封装
│   │   ├── loader.py               # [NEW] 知识库文档加载与分块（TextSplitter）
│   │   └── docs/
│   │       ├── financial_basics.md # [NEW] 金融基础概念知识库（PE、EPS、ROE 等术语解释）
│   │       └── financial_metrics.md# [NEW] 财务指标详解知识库（利润表、资产负债表关键指标）
│   └── prompts/
│       ├── agent_prompt.py         # [NEW] ReAct Agent 系统 Prompt，要求区分数据与分析
│       └── rag_prompt.py           # [NEW] RAG 链 Prompt 模板，要求标注来源
│
├── frontend/
│   ├── package.json                # [NEW] Vue 3 + Vite 项目配置
│   ├── vite.config.ts              # [NEW] Vite 配置，API 代理到后端 8000 端口
│   ├── tailwind.config.ts          # [NEW] TailwindCSS 配置
│   ├── src/
│   │   ├── main.ts                 # [NEW] Vue 应用挂载入口
│   │   ├── App.vue                 # [NEW] 根组件，布局框架
│   │   ├── types/
│   │   │   └── chat.ts             # [NEW] Message、SourceTag、ChatSession 等 TypeScript 类型定义
│   │   ├── stores/
│   │   │   └── chat.ts             # [NEW] Pinia store，管理会话列表、当前消息流、loading 状态
│   │   ├── composables/
│   │   │   └── useChat.ts          # [NEW] SSE 连接管理、消息发送、流式内容追加逻辑
│   │   ├── components/
│   │   │   ├── ChatWindow.vue      # [NEW] 主对话区，消息列表滚动、流式 token 渲染
│   │   │   ├── MessageBubble.vue   # [NEW] 单条消息气泡，Markdown 渲染（含表格/代码块），数据来源标签
│   │   │   ├── InputBar.vue        # [NEW] 底部输入框，发送按钮，快捷问题示例
│   │   │   └── SourceBadge.vue     # [NEW] 数据来源标签组件（Market API / RAG / Web Search）
│   │   └── assets/
│   │       └── style.css           # [NEW] 全局样式，TailwindCSS 指令
│
└── README.md                       # [MODIFY] 补充系统架构图、技术选型、Prompt 设计思路、数据来源、扩展思考
```

---

## 关键代码结构

```python
# backend/core/router.py - 路由分类结果
class RouteResult(BaseModel):
    question_type: Literal["market", "knowledge", "hybrid"]
    ticker: Optional[str]       # 识别到的股票代码
    time_range: Optional[str]   # 识别到的时间范围

# backend/tools/market_tools.py - 工具签名
def get_stock_price(ticker: str) -> dict          # 当前价格 + 基本信息
def get_price_history(ticker: str, days: int) -> dict  # N日历史价格 + 涨跌幅
def calculate_change(ticker: str, period: str) -> dict # 指定周期涨跌分析
```

```typescript
// frontend/src/types/chat.ts
interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sourceType?: 'market_api' | 'rag' | 'web_search' | 'hybrid'
  isStreaming?: boolean
  timestamp: Date
}
```

## 设计风格

采用 **金融科技风格（FinTech Dark Theme）**，深色背景配合科技蓝主色调，营造专业、沉稳的金融分析工具氛围。整体布局参考主流 AI 对话产品（如 ChatGPT、Perplexity），左侧历史会话面板 + 右侧主对话区的经典两栏结构。

## 页面规划

系统为单页应用（SPA），核心为一个对话主页面，含以下功能区块。

---

### 页面一：主对话页（Chat Page）

#### Block 1 - 顶部导航栏

深色顶栏（#0F1623），左侧品牌 Logo + 系统名称"FinAsset AI"，右侧显示当前 LLM 模型标识。高度 56px，底部有细微分割线。

#### Block 2 - 左侧会话历史面板

宽度 260px，深色背景（#141B27），列出历史会话列表，每条显示会话标题（取自首条问题）和时间。顶部有"新建对话"按钮，带科技蓝边框。支持折叠/展开。

#### Block 3 - 主对话区（消息流）

占据剩余宽度，背景（#0D1321），消息气泡区域居中最大宽度 800px。用户消息右对齐，深蓝色背景；AI 回复左对齐，卡片式深灰背景（#1A2234），支持 Markdown 表格渲染。流式输出时显示光标闪烁动效。

#### Block 4 - 数据来源标签区

每条 AI 回复底部展示来源标签：`Market API`（蓝色）、`RAG`（绿色）、`Web Search`（紫色）。点击可展开查看原始数据片段。

#### Block 5 - 快捷问题示例区

首次加载（空会话）时展示 4 个示例问题卡片，如"BABA 最近 7 天走势？""什么是市盈率？"，点击直接发送。卡片为圆角描边风格，hover 时蓝色高亮。

#### Block 6 - 底部输入框

固定底部，深色输入区（#1A2234），圆角大输入框，右侧发送按钮（科技蓝渐变）。输入框支持多行，Shift+Enter 换行，Enter 发送。发送中显示停止按钮。