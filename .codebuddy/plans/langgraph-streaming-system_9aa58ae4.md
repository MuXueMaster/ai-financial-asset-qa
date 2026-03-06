---
name: langgraph-streaming-system
overview: 使用 LangGraph 重构核心流式生成系统，引入状态图架构实现并行工具调用、动态路由、低延迟流式响应和完善错误处理。
todos:
  - id: llm-manager-and-router-cache
    content: 新建 llm_manager.py 实现 LLM 单例复用，并在 router.py 中集成路由结果缓存
    status: completed
  - id: build-langgraph-core
    content: 新建 graph.py，定义 GraphState 和四节点 StateGraph，实现动态路由条件边
    status: completed
    dependencies:
      - llm-manager-and-router-cache
  - id: refactor-agent-parallel
    content: 重构 agent.py，用 asyncio.gather + asyncio.to_thread 实现工具并行调用
    status: completed
    dependencies:
      - llm-manager-and-router-cache
  - id: refactor-rag-and-chat
    content: 改造 rag_chain.py 接入 LLM 单例，更新 chat.py 以驱动 LangGraph 图并适配 SSE 事件输出
    status: completed
    dependencies:
      - build-langgraph-core
      - refactor-agent-parallel
  - id: error-handling-and-validation
    content: 补充 GraphError 异常类、error_handler 节点逻辑，并端到端验证流式输出格式
    status: completed
    dependencies:
      - refactor-rag-and-chat
---

## 用户需求

基于现有金融资产问答系统，使用 LangGraph 框架对后端核心处理流程进行重构优化，目标是构建一个高效、可扩展的流式生成系统。

## 产品概述

在现有 FastAPI + LangChain 架构之上，引入 LangGraph 状态图机制，将原先线性管道改造为有状态的图驱动执行流程，实现工具并行调用、LLM 实例复用、路由缓存和增强错误处理。

## 核心功能

- **LangGraph 状态图**：新增 `backend/core/graph.py`，定义 `GraphState` 状态结构和完整节点图，覆盖路由 → 分支 → 工具调用 → 生成全流程
- **工具并行执行**：市场数据节点中将价格、历史、基本面、新闻四个工具调用由串行改为 `asyncio.gather` 并行执行，按需动态决定调用哪些工具
- **LLM 实例复用**：在应用启动时统一初始化 Router/Agent/RAG 三个 LLM 实例，通过单例模式复用，消除每次请求重建的开销
- **路由结果缓存**：对 `classify_question()` 的结果按问题文本做 TTL 缓存（复用现有 `SimpleCache`），相似问题直接命中缓存跳过 LLM 路由调用
- **结构化错误处理**：在 Graph 各节点中细化异常捕获，区分工具错误、模型错误、路由错误，向前端发送带 `error_code` 的结构化错误事件，并保持降级输出
- **流式适配层**：`chat.py` 中的 `generate_stream()` 改为驱动 LangGraph 图执行并消费其流式输出，保持 SSE 事件格式不变，对前端完全透明

## 技术栈

- **运行时**：Python 3.11 + asyncio，FastAPI 0.115，Uvicorn
- **核心框架**：LangGraph 1.0.10（已在 requirements.txt），LangChain 1.2.10
- **LLM 接入**：langchain-openai 1.1.10，ChatOpenAI（streaming=True）
- **向量检索**：ChromaDB + text-embedding-3-small
- **市场数据**：yfinance（同步 IO，通过 asyncio.to_thread 包装为异步）
- **缓存**：现有 `SimpleCache`（内存 TTL 缓存）

---

## 实现思路

**核心策略**：以 LangGraph `StateGraph` 替换 `generate_stream()` 中的线性 if-else 管道，将问答流程建模为有向状态图。每个节点（路由、市场Agent、RAG）均为独立异步函数，通过 `GraphState` TypedDict 共享状态，图执行引擎负责分支路由和状态传递。流式输出通过 LangGraph 的 `.astream_events()` 接口消费，事件格式与现有 SSE 协议保持完全兼容。

**关键技术决策**：

1. **选用 `astream_events` 而非 `astream`**：`astream_events` 可以捕获图执行过程中所有节点的中间事件（on_tool_start/on_llm_stream等），天然支持将工具调用进度实时推送给前端，比手动 yield 更优雅
2. **并行工具调用**：market agent 节点内用 `asyncio.gather` 并发调用多个 yfinance 工具（底层同步 IO 用 `asyncio.to_thread` 包装），理论上将串行 4×0.5s 降至约 0.5~1s
3. **LLM 单例复用**：在 `backend/core/llm_manager.py` 中集中管理三个 `ChatOpenAI` 实例，以 `@lru_cache` 保证进程内唯一，消除每次请求 ~10ms 的实例创建开销
4. **路由缓存**：对路由结果以问题文本为 key 缓存（TTL=300s，复用 `SimpleCache`），命中时直接返回，跳过一次 LLM API 调用（节省 200~500ms）
5. **保留现有 RAG 链逻辑**：`rag_chain.py` 核心检索和生成逻辑不变，只将调用入口包装进 Graph 节点，降低改动风险

---

## 实现注意事项

- **asyncio.to_thread 兼容性**：yfinance 的 `history()` 和 `info` 是同步阻塞调用，必须通过 `asyncio.to_thread` 包装，否则会阻塞事件循环。现有 `_get_stock_price_raw` 等函数内含 `time.sleep`（速率保护），`to_thread` 包装后可安全并发
- **LangGraph 版本适配**：langgraph 1.0.10 的 `StateGraph` API 使用 `add_node/add_edge/add_conditional_edges`，`CompiledGraph.astream_events` 返回 `AsyncIterator[StreamEvent]`，需按 `event["event"]` 字段过滤 `on_llm_stream`、`on_tool_start` 等事件
- **SimpleCache 线程安全**：现有 `SimpleCache` 无锁，在 asyncio 单线程模型下访问安全；但若启用多 worker，需注意各 worker 有独立缓存实例（内存缓存不跨进程共享，属已知限制）
- **SSE 事件格式向后兼容**：`chat.py` 改动只影响内部调用链，输出的 `type: route/step/tool_call/tool_result/token/sources/done/error` 事件格式保持不变，前端无需任何修改
- **错误降级**：各节点捕获异常后将错误信息写入 `GraphState.error` 字段，图通过条件边检测 error 字段并路由到 `error_handler` 节点，该节点负责生成降级文本流，而非直接抛出异常导致连接中断
- **避免循环导入**：`llm_manager.py` 只依赖 `config.py`；`graph.py` 依赖 `llm_manager`、`router`、`agent`、`rag_chain`，不反向依赖 `api/`

---

## 架构设计

```mermaid
graph TD
    A[FastAPI /api/chat] -->|ChatRequest| B[generate_stream]
    B --> C[FinancialGraph.astream_events]

    subgraph LangGraph StateGraph
        C --> D{router_node\n路由分类+缓存}
        D -->|market/hybrid| E[market_agent_node\n并行工具调用]
        D -->|knowledge| F[rag_node\n向量检索+生成]
        D -->|error| G[error_handler_node]
        E -->|error| G
        F -->|error| G
        E --> H[END]
        F --> H
        G --> H
    end

    subgraph LLM Manager 单例
        I[router_llm\ngpt-4o-mini temp=0]
        J[agent_llm\ngpt-4o-mini temp=0.2 streaming]
        K[rag_llm\ngpt-4o-mini temp=0.3 streaming]
    end

    subgraph 并行工具层
        E --> L[asyncio.gather]
        L --> M[to_thread: get_stock_price]
        L --> N[to_thread: get_price_history]
        L --> O[to_thread: get_fundamentals]
        L --> P[to_thread: search_news]
    end

    subgraph 缓存层
        D -->|查询| Q[SimpleCache\nroute_cache TTL=300s]
        Q -->|命中| D
    end
```

---

## 目录结构

```
backend/
├── core/
│   ├── graph.py          # [NEW] LangGraph 状态图核心。定义 GraphState TypedDict（question/route_result/tool_results/answer_tokens/error/source_type/sources 字段）；构建 StateGraph，注册 router_node/market_agent_node/rag_node/error_handler_node 四个节点；通过 add_conditional_edges 实现动态路由；暴露 build_graph() 返回 CompiledGraph 单例
│   ├── llm_manager.py    # [NEW] LLM 实例统一管理。用 @lru_cache 实现 get_router_llm()/get_agent_llm()/get_rag_llm() 三个单例工厂函数，从 get_settings() 读取模型名称和 API 配置，消除每次请求重建 ChatOpenAI 的开销
│   ├── agent.py          # [MODIFY] 市场数据分析器重构。新增 run_market_agent_parallel() 函数，使用 asyncio.gather + asyncio.to_thread 并行调用四个工具；工具选择逻辑（按关键词决策）保持不变；LLM 实例改用 get_agent_llm() 复用；保留原 run_market_agent() 作为兼容别名
│   ├── router.py         # [MODIFY] 路由分类器增强。在 classify_question() 中加入路由缓存逻辑（以问题文本为 key，TTL=300s）；LLM 实例改用 get_router_llm() 复用；其余分类逻辑不变
│   └── rag_chain.py      # [MODIFY] RAG 链微调。LLM 实例改用 get_rag_llm() 复用；其余检索和生成逻辑不变
├── api/
│   └── chat.py           # [MODIFY] 流式端点适配层。generate_stream() 改为调用 graph.py 的 FinancialGraph，驱动 astream_events() 并将图事件映射为现有 SSE 事件格式（route/step/tool_call/tool_result/token/sources/done/error）；对前端完全透明
└── utils/
    └── exceptions.py     # [MODIFY] 补充 GraphError 异常类，用于 LangGraph 节点内的图执行错误标识
```

---

## 关键数据结构

```python
# backend/core/graph.py
from typing import TypedDict, Optional, List, Any
from core.router import RouteResult

class GraphState(TypedDict):
    """LangGraph 全局状态，在所有节点间传递"""
    question: str                          # 用户原始问题
    history: list                          # 对话历史
    route_result: Optional[RouteResult]    # 路由分类结果
    tool_results: List[tuple]              # [(title, content), ...]
    source_type: Optional[str]             # market_api / rag / hybrid
    sources: List[dict]                    # RAG 文档来源列表
    stream_events: List[dict]              # 待推送的流式事件队列
    error: Optional[str]                   # 节点错误信息（非空则路由到 error_handler）
    error_code: Optional[str]              # 错误类型标识
```

## Agent Extensions

### SubAgent

- **code-explorer**
- 用途：在实现过程中跨文件搜索 LangGraph API 用法模式、验证 asyncio.to_thread 在现有工具函数中的调用边界、确认 astream_events 事件字段格式
- 预期结果：准确定位所有需要修改的调用点，确保改造范围精确，避免遗漏或误改