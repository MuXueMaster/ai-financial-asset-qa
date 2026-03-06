"""
LangGraph 状态图核心模块
将金融问答流程建模为有向状态图：路由 → 分支 → 工具收集 → 流式生成

架构说明：
  - router_node      : 路由分类（带缓存），决定走 market 还是 rag 分支
  - market_agent_node: 并行调用市场数据工具，将结果写入 GraphState
  - rag_node         : 向量检索 + 上下文组装，将结果写入 GraphState
  - error_handler_node: 捕获节点错误，生成结构化降级响应

流式输出策略：
  节点只负责工具调用和上下文组装，将中间事件列表写入 GraphState.stream_events。
  chat.py 的 generate_stream() 通过 asyncio.Queue 桥接，消费 stream_events 并转为 SSE。
  真正的 LLM 流式 token 在 generate_stream() 中驱动（节点提供上下文，API层流式生成）。
"""
import asyncio
from functools import lru_cache
from typing import TypedDict, Optional, List, AsyncGenerator

from langgraph.graph import StateGraph, END

from core.router import RouteResult, classify_question
from utils.logger import get_logger
from utils.exceptions import RouterError, AgentError, RAGError, GraphError

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# GraphState：图节点间共享的全局状态
# ---------------------------------------------------------------------------

class GraphState(TypedDict):
    """LangGraph 全局状态，在所有节点间传递"""
    question: str                          # 用户原始问题
    history: list                          # 对话历史
    route_result: Optional[RouteResult]    # 路由分类结果
    tool_results: List[tuple]              # [(title, content), ...]  agent 工具结果
    source_type: Optional[str]             # market_api / rag / hybrid
    sources: List[dict]                    # RAG 文档来源列表
    stream_events: List[dict]              # 节点产生的中间 SSE 事件（step/tool_call/tool_result/sources）
    error: Optional[str]                   # 节点错误信息（非空则路由到 error_handler）
    error_code: Optional[str]              # 错误类型标识
    rag_context: Optional[str]             # RAG 检索组装好的上下文文本


# ---------------------------------------------------------------------------
# 节点函数
# ---------------------------------------------------------------------------

async def router_node(state: GraphState) -> GraphState:
    """
    路由节点：对用户问题分类，写入 route_result。
    支持缓存命中，缓存未命中时调用 LLM 路由器。
    """
    events: List[dict] = list(state.get("stream_events") or [])
    try:
        route_result = await classify_question(state["question"])
        events.append({"type": "route", "data": route_result.model_dump()})
        logger.info(f"路由完成: type={route_result.question_type}, ticker={route_result.ticker}")
        return {
            **state,
            "route_result": route_result,
            "stream_events": events,
            "error": None,
            "error_code": None,
        }
    except Exception as e:
        logger.error(f"路由节点异常: {e}")
        return {
            **state,
            "route_result": None,
            "stream_events": events,
            "error": str(e),
            "error_code": "ROUTER_ERROR",
        }


async def market_agent_node(state: GraphState) -> GraphState:
    """
    市场数据节点：并行调用工具，将结果和中间事件写入 GraphState。
    不负责 LLM 流式生成（由 generate_stream 驱动）。
    """
    from core.agent import _decide_tools, _fetch_tool, _format_history
    import random

    events: List[dict] = list(state.get("stream_events") or [])
    route_info: RouteResult = state["route_result"]
    question = state["question"]

    events.append({"type": "source_type", "data": "market_api"})

    # 提取股票代码
    from core.agent import _extract_ticker_from_question
    ticker = route_info.ticker or _extract_ticker_from_question(question)

    if not ticker:
        events.append({"type": "step", "data": "识别股票代码中..."})
        return {
            **state,
            "stream_events": events,
            "error": "无法识别股票代码",
            "error_code": "TICKER_NOT_FOUND",
        }

    events.append({"type": "step", "data": f"正在并行获取 {ticker} 的市场数据..."})

    # 决定工具集
    tool_flags = _decide_tools(question)
    active_tools = [name for name, needed in tool_flags.items() if needed]

    for name in active_tools:
        events.append({"type": "tool_call", "data": {"tool": name, "input": ticker}})

    # 并行调用工具
    tasks = [
        _fetch_tool(name, ticker, route_info, jitter=round(i * 0.15 + random.uniform(0, 0.1), 3))
        for i, name in enumerate(active_tools)
    ]
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    tool_results: List[tuple] = []
    for name, raw in zip(active_tools, raw_results):
        if isinstance(raw, Exception):
            logger.warning(f"工具 {name} 失败: {raw}")
            tool_results.append((name, f"获取失败: {str(raw)}"))
        else:
            title, content = raw
            tool_results.append((title, content))
            events.append({"type": "tool_result", "data": content[:500]})

    events.append({"type": "step", "data": "正在分析数据并生成回答..."})

    return {
        **state,
        "tool_results": tool_results,
        "stream_events": events,
        "source_type": "market_api",
        "error": None,
    }


async def rag_node(state: GraphState) -> GraphState:
    """
    RAG 节点：向量检索 + Web 搜索补充，将上下文和来源写入 GraphState。
    不负责 LLM 流式生成（由 generate_stream 驱动）。
    """
    from knowledge.vectorstore import similarity_search
    from tools.search_tools import web_search
    from core.rag_chain import _format_docs, _build_history_messages

    events: List[dict] = list(state.get("stream_events") or [])
    question = state["question"]

    try:
        # 1. 向量检索
        events.append({"type": "step", "data": "正在检索知识库..."})
        docs = await asyncio.to_thread(similarity_search, question, 4)
        logger.info(f"RAG 检索返回 {len(docs)} 个文档")

        # 2. Web 搜索补充（知识库不足时）
        web_context = ""
        source_type = "rag"
        if len(docs) < 2:
            events.append({"type": "step", "data": "正在进行 Web 搜索补充..."})
            try:
                web_context_raw = await asyncio.to_thread(web_search.invoke, question)
                web_context = f"\n\n---\n\n[Web 搜索结果]\n{web_context_raw}"
                source_type = "hybrid"
                logger.info("Web 搜索补充完成")
            except Exception as e:
                logger.warning(f"Web 搜索失败: {e}")

        # 3. 组装上下文
        from core.rag_chain import _format_docs
        rag_context = _format_docs(docs) + web_context

        # 4. 来源元数据
        source_list = []
        for doc in docs:
            source_list.append({
                "type": "knowledge",
                "source": doc.metadata.get("source", "知识库"),
                "section": " > ".join(filter(None, [
                    doc.metadata.get("h1", ""),
                    doc.metadata.get("h2", ""),
                ])),
                "snippet": doc.page_content[:120] + "...",
            })
        if web_context:
            source_list.append({"type": "web_search", "source": "DuckDuckGo Web Search"})

        events.append({"type": "source_type", "data": source_type})
        events.append({"type": "sources", "data": source_list})
        events.append({"type": "step", "data": "正在生成回答..."})

        return {
            **state,
            "rag_context": rag_context,
            "sources": source_list,
            "source_type": source_type,
            "stream_events": events,
            "error": None,
        }

    except Exception as e:
        logger.error(f"RAG 节点异常: {e}")
        return {
            **state,
            "stream_events": events,
            "error": str(e),
            "error_code": "RAG_ERROR",
        }


async def error_handler_node(state: GraphState) -> GraphState:
    """
    错误处理节点：将错误信息格式化为降级响应事件，写入 stream_events。
    """
    events: List[dict] = list(state.get("stream_events") or [])
    error_msg = state.get("error", "未知错误")
    error_code = state.get("error_code", "UNKNOWN_ERROR")

    logger.error(f"图错误处理: code={error_code}, msg={error_msg}")

    # 特殊处理：股票代码未识别 → 输出引导文本而非错误
    if error_code == "TICKER_NOT_FOUND":
        events.append({
            "type": "token",
            "data": "抱歉，我无法识别您查询的股票代码。请提供具体的股票代码，如 BABA、TSLA、AAPL，或明确说出公司名称。"
        })
    else:
        events.append({
            "type": "error",
            "data": error_msg,
            "error_code": error_code,
        })
        events.append({
            "type": "token",
            "data": f"抱歉，处理您的请求时遇到了问题（{error_code}）：{error_msg}\n\n请稍后重试，或换一种方式提问。"
        })

    return {**state, "stream_events": events}


# ---------------------------------------------------------------------------
# 路由条件函数
# ---------------------------------------------------------------------------

def _route_after_router(state: GraphState) -> str:
    """路由节点后的条件边：决定下一节点"""
    if state.get("error"):
        return "error_handler"
    route_result = state.get("route_result")
    if route_result and route_result.question_type in ("market", "hybrid"):
        return "market_agent"
    return "rag"


def _route_after_agent(state: GraphState) -> str:
    """市场 Agent 节点后的条件边"""
    if state.get("error"):
        return "error_handler"
    return END


def _route_after_rag(state: GraphState) -> str:
    """RAG 节点后的条件边"""
    if state.get("error"):
        return "error_handler"
    return END


# ---------------------------------------------------------------------------
# 图构建
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def build_graph():
    """
    构建并编译 LangGraph StateGraph（单例，应用生命周期内复用）。

    Returns:
        CompiledGraph: 编译后的图实例
    """
    graph = StateGraph(GraphState)

    # 注册节点
    graph.add_node("router", router_node)
    graph.add_node("market_agent", market_agent_node)
    graph.add_node("rag", rag_node)
    graph.add_node("error_handler", error_handler_node)

    # 入口节点
    graph.set_entry_point("router")

    # 条件边
    graph.add_conditional_edges(
        "router",
        _route_after_router,
        {
            "market_agent": "market_agent",
            "rag": "rag",
            "error_handler": "error_handler",
        }
    )
    graph.add_conditional_edges(
        "market_agent",
        _route_after_agent,
        {
            "error_handler": "error_handler",
            END: END,
        }
    )
    graph.add_conditional_edges(
        "rag",
        _route_after_rag,
        {
            "error_handler": "error_handler",
            END: END,
        }
    )
    graph.add_edge("error_handler", END)

    compiled = graph.compile()
    compiled.get_graph().draw_mermaid_png(output_file_path="workflow.png")
    logger.info("LangGraph StateGraph 编译完成")
    return compiled


async def run_graph_stream(
    question: str,
    history: list,
) -> AsyncGenerator[dict, None]:
    """
    驱动图执行，流式 yield SSE 事件。

    执行分两阶段：
      1. 图执行阶段（router → agent/rag）：收集 stream_events（step/tool_call/tool_result/sources）
      2. LLM 流式生成阶段：根据最终 GraphState 调用对应链路流式 token

    Args:
        question: 用户问题
        history: 对话历史

    Yields:
        dict: SSE 事件字典（type + data）
    """
    graph = build_graph()

    initial_state: GraphState = {
        "question": question,
        "history": history,
        "route_result": None,
        "tool_results": [],
        "source_type": None,
        "sources": [],
        "stream_events": [],
        "error": None,
        "error_code": None,
        "rag_context": None,
    }

    # Phase 1：图节点执行（工具调用、路由、检索）
    final_state: GraphState = await graph.ainvoke(initial_state)

    # 推送节点产生的所有中间事件
    for event in final_state.get("stream_events") or []:
        yield event

    # 如果 error_handler 已经生成了 token 事件（如 TICKER_NOT_FOUND），直接返回
    already_has_token = any(e.get("type") == "token" for e in (final_state.get("stream_events") or []))
    if already_has_token:
        return

    # 如果有错误事件，停止（不进行 LLM 生成）
    if final_state.get("error"):
        return

    # Phase 2：LLM 流式生成
    source_type = final_state.get("source_type")

    if source_type == "market_api":
        # 市场 Agent：基于工具结果流式生成
        async for token_event in _stream_agent_answer(final_state):
            yield token_event
    else:
        # RAG：基于检索上下文流式生成
        async for token_event in _stream_rag_answer(final_state):
            yield token_event


async def _stream_agent_answer(state: GraphState) -> AsyncGenerator[dict, None]:
    """Agent 分支的 LLM 流式生成"""
    from langchain_core.messages import HumanMessage
    from core.llm_manager import get_agent_llm
    from core.agent import _format_history
    from prompts.agent_prompt import AGENT_SYSTEM_PROMPT

    tool_results = state.get("tool_results") or []
    question = state["question"]
    history = state.get("history") or []

    context_parts = [f"## 用户问题\n{question}"]
    for title, result in tool_results:
        if "获取失败" not in result:
            context_parts.append(f"## {title}\n{result}")
    context = "\n\n".join(context_parts)

    analysis_prompt = f"""{AGENT_SYSTEM_PROMPT}

## 分析数据
{context}

## 任务要求
基于以上数据，对用户的问题进行专业、结构化的分析回答。请：

1. **客观数据**：准确引用价格、指标等具体数字
2. **趋势分析**：分析涨跌趋势和关键转折点
3. **影响因素**：结合新闻信息分析可能原因
4. **投资提示**：给出中性的观察和注意事项

请用 Markdown 格式回答，包含表格、要点等结构化内容。"""

    messages = _format_history(history)
    messages.append(HumanMessage(content=analysis_prompt))

    try:
        llm = get_agent_llm()
        async for chunk in llm.astream(messages):
            if hasattr(chunk, 'content') and chunk.content:
                yield {"type": "token", "data": chunk.content}
            elif isinstance(chunk, str):
                yield {"type": "token", "data": chunk}
    except Exception as e:
        logger.error(f"Agent LLM 流式生成失败: {e}")
        yield {"type": "error", "data": str(e), "error_code": "AGENT_LLM_ERROR"}
        # 降级输出原始工具数据
        for title, result in tool_results:
            if "获取失败" not in result:
                yield {"type": "token", "data": f"### {title}\n{result[:300]}...\n\n"}


async def _stream_rag_answer(state: GraphState) -> AsyncGenerator[dict, None]:
    """RAG 分支的 LLM 流式生成"""
    from langchain_core.messages import HumanMessage
    from core.llm_manager import get_rag_llm
    from core.rag_chain import _build_history_messages
    from prompts.rag_prompt import get_rag_prompt

    rag_context = state.get("rag_context") or "（知识库中未找到相关内容）"
    question = state["question"]
    history = state.get("history") or []

    prompt = get_rag_prompt()
    try:
        formatted = prompt.format_messages(context=rag_context, question=question)
    except Exception:
        formatted_text = prompt.format(context=rag_context, question=question)
        formatted = [{"role": "system", "content": formatted_text}]

    history_msgs = _build_history_messages(history)
    if history_msgs and isinstance(formatted, list):
        formatted = [formatted[0]] + history_msgs + [formatted[-1]] if len(formatted) > 1 else history_msgs

    try:
        llm = get_rag_llm()
        async for chunk in llm.astream(formatted):
            if hasattr(chunk, 'content') and chunk.content:
                yield {"type": "token", "data": chunk.content}
            elif isinstance(chunk, str):
                yield {"type": "token", "data": chunk}
    except Exception as e:
        logger.error(f"RAG LLM 流式生成失败: {e}")
        yield {"type": "error", "data": str(e), "error_code": "RAG_LLM_ERROR"}
        yield {"type": "token", "data": "抱歉，生成回答时出现错误，请稍后重试。"}
