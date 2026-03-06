"""
市场数据分析器：绑定市场数据工具，处理行情类和混合类问题，流式输出
优化版本：asyncio.gather 并行工具调用 + LLM 单例复用
"""
import asyncio
import random
from typing import AsyncGenerator

from langchain_core.messages import HumanMessage, AIMessage

from core.router import RouteResult
from core.llm_manager import get_agent_llm
from tools.market_tools import _get_price_history_raw, _get_stock_price_raw, _get_stock_fundamentals_raw
from tools.search_tools import search_stock_news
from prompts.agent_prompt import AGENT_SYSTEM_PROMPT
from utils.logger import get_logger
import re

logger = get_logger(__name__)


def _format_history(history: list) -> list:
    """将历史对话转为 LangChain 消息列表"""
    messages = []
    for msg in history[-6:]:  # 最近 3 轮对话
        if msg.role == "user":
            messages.append(HumanMessage(content=msg.content))
        else:
            messages.append(AIMessage(content=msg.content))
    return messages


def _extract_ticker_from_question(question: str) -> str:
    """从问题中提取股票代码"""
    ticker_pattern = r'\b([A-Z]{1,5}(?:\.[A-Z]{1,3})?)\b'
    matches = re.findall(ticker_pattern, question.upper())
    common_words = {'THE', 'AND', 'FOR', 'ARE', 'CAN', 'WILL', 'HAS', 'HAVE', 'WHAT', 'HOW', 'WHEN', 'WHERE', 'WHY'}
    for match in matches:
        if match not in common_words:
            return match
    return ""


def _decide_tools(question: str) -> dict:
    """
    根据问题关键词决定需要调用哪些工具。
    返回 dict，key 为工具名，value 为 bool。
    """
    q = question.lower()
    return {
        "price": True,  # 始终获取基础价格
        "history": any(k in q for k in ["历史", "走势", "过去", "近期", "趋势", "天", "月", "年"]),
        "fundamentals": any(k in q for k in ["基本面", "财务", "市盈", "估值", "营收", "利润", "市", "财报", "季报", "年报"]),
        "news": any(k in q for k in ["新闻", "消息", "为什么", "原因", "影响", "近期"]),
    }


async def _fetch_tool(name: str, ticker: str, route_info: RouteResult, jitter: float = 0.0) -> tuple[str, str]:
    """
    在独立线程中执行单个同步工具，返回 (title, result)。
    jitter: 随机延迟（秒），避免并发时速率保护逻辑竞争。
    """
    if jitter > 0:
        await asyncio.sleep(jitter)

    if name == "price":
        result = await asyncio.to_thread(_get_stock_price_raw, ticker)
        return ("价格信息", result)

    elif name == "history":
        time_range = route_info.time_range or "7d"
        days = 7
        if time_range.endswith("d"):
            days = int(time_range[:-1])
        elif time_range.endswith("mo"):
            days = int(time_range[:-2]) * 30
        elif time_range.endswith("y"):
            days = int(time_range[:-1]) * 365
        result = await asyncio.to_thread(_get_price_history_raw, ticker, days)
        return ("历史走势", result)

    elif name == "fundamentals":
        result = await asyncio.to_thread(_get_stock_fundamentals_raw, ticker)
        return ("基本面", result)

    elif name == "news":
        company = route_info.company_name or ""
        # search_stock_news 是 LangChain @tool，底层是同步的
        result = await asyncio.to_thread(
            lambda: search_stock_news.invoke({"ticker": ticker, "company_name": company})
        )
        return ("相关新闻", result)

    return (name, "未知工具")


async def run_market_agent(
    question: str,
    route_info: RouteResult,
    history: list,
) -> AsyncGenerator[dict, None]:
    """
    执行市场数据分析，流式返回结果。
    使用 asyncio.gather 并行调用所有需要的工具，显著降低延迟。

    流式事件类型：
      - {"type": "step", "data": "..."}       执行步骤提示
      - {"type": "tool_call", "data": {...}}  工具调用信息
      - {"type": "tool_result", "data": "..."} 工具返回摘要
      - {"type": "token", "data": "..."}      最终回答逐 token
      - {"type": "source_type", "data": "market_api"} 来源标识
    """
    yield {"type": "source_type", "data": "market_api"}

    # 确定股票代码
    ticker = route_info.ticker or _extract_ticker_from_question(question)

    if not ticker:
        yield {"type": "step", "data": "识别股票代码中..."}
        yield {"type": "token", "data": "抱歉，我无法识别您查询的股票代码。请提供具体的股票代码，如 BABA、TSLA、AAPL，或明确说出公司名称。"}
        return

    yield {"type": "step", "data": f"正在并行获取 {ticker} 的市场数据..."}

    # 决定调用哪些工具
    tool_flags = _decide_tools(question)
    active_tools = [name for name, needed in tool_flags.items() if needed]

    # 发送工具调用事件
    for name in active_tools:
        yield {"type": "tool_call", "data": {"tool": name, "input": ticker}}

    # 并行调用所有工具（各工具加随机 jitter 避免速率保护竞争）
    tasks = [
        _fetch_tool(name, ticker, route_info, jitter=round(i * 0.15 + random.uniform(0, 0.1), 3))
        for i, name in enumerate(active_tools)
    ]

    tool_results: list[tuple[str, str]] = []
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    for name, raw in zip(active_tools, raw_results):
        if isinstance(raw, Exception):
            logger.warning(f"工具 {name} 调用失败: {raw}")
            tool_results.append((name, f"获取失败: {str(raw)}"))
        else:
            title, content = raw
            tool_results.append((title, content))
            yield {"type": "tool_result", "data": content[:500]}

    # LLM 分析和流式生成
    yield {"type": "step", "data": "正在分析数据并生成回答..."}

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
        # 降级：直接输出工具原始数据
        yield {"type": "token", "data": f"## {ticker} 市场数据汇总\n\n"}
        for title, result in tool_results:
            if "获取失败" not in result:
                yield {"type": "token", "data": f"### {title}\n{result[:300]}...\n\n"}
            else:
                yield {"type": "token", "data": f"### {title}\n{result}\n\n"}
        yield {"type": "token", "data": "\n*注：由于技术限制，当前仅提供原始数据汇总。建议稍后重试获取完整分析。*"}
