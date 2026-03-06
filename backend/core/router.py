"""
LLM 路由器：使用 gpt-4o-mini 对问题进行分类
支持路由结果 TTL 缓存，相同问题直接命中缓存，跳过 LLM 调用
"""
import hashlib
from pydantic import BaseModel, Field
from typing import Literal, Optional
from langchain_core.prompts import ChatPromptTemplate

from core.llm_manager import get_router_llm
from utils.cache import SimpleCache
from utils.logger import get_logger

logger = get_logger(__name__)

# 路由结果专用缓存（TTL=300s，独立于全局数据缓存）
_route_cache = SimpleCache(ttl=300)


class RouteResult(BaseModel):
    question_type: Literal["market", "knowledge", "hybrid"] = Field(
        description="问题类型：market=行情类，knowledge=知识类，hybrid=混合类"
    )
    ticker: Optional[str] = Field(
        default=None,
        description="识别到的主要股票代码（大写），如 BABA、TSLA、AAPL。港股加 .HK，A股加 .SS/.SZ"
    )
    company_name: Optional[str] = Field(
        default=None,
        description="识别到的公司名称，如 阿里巴巴、特斯拉"
    )
    time_range: Optional[str] = Field(
        default=None,
        description="识别到的时间范围，如 7d、30d、1y"
    )


ROUTER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个金融问答路由分类器。根据用户问题，判断应走哪条链路，并提取关键参数。

分类规则：
- **market**：涉及具体资产的实时/历史价格、涨跌幅、走势、财报表现、股价分析等需要实时数据的问题
- **knowledge**：涉及金融概念解释、指标定义、会计术语、宏观经济知识等通用知识性问题
- **hybrid**：同时涉及具体资产行情 AND 金融知识的问题（如"阿里巴巴PE是多少，合理吗？"）

股票代码规则：
- 美股：直接大写代码，如 BABA、TSLA、AAPL、NVDA
- 港股：代码 + .HK，如 0700.HK（腾讯）、9988.HK（阿里港股）
- A股上交所：代码 + .SS，如 600036.SS（招行）
- A股深交所：代码 + .SZ，如 000858.SZ（五粮液）

时间范围规则：
- "最近7天/一周" → 7d
- "最近一个月/30天" → 30d
- "近三个月/季度" → 90d
- "近半年" → 180d
- "近一年" → 365d
- 未指定 → 7d（默认）

请以 JSON 格式返回分类结果。"""),
    ("human", "{question}"),
])


def _make_cache_key(question: str) -> str:
    """生成路由缓存 key（对问题文本做 MD5，避免长 key）"""
    return "route:" + hashlib.md5(question.strip().lower().encode()).hexdigest()


async def classify_question(question: str) -> RouteResult:
    """
    对用户问题进行分类，返回路由结果。
    优先命中缓存，缓存未命中时调用 LLM 并将结果写入缓存。

    Args:
        question: 用户输入的问题文本

    Returns:
        RouteResult: 路由分类结果（含 question_type/ticker/company_name/time_range）
    """
    cache_key = _make_cache_key(question)

    # 1. 查路由缓存
    cached = _route_cache.get(cache_key)
    if cached is not None:
        logger.debug(f"路由缓存命中: {question[:40]}...")
        return cached

    # 2. 调用 LLM 分类（复用单例）
    llm = get_router_llm()
    structured_llm = llm.with_structured_output(RouteResult)
    chain = ROUTER_PROMPT | structured_llm
    result: RouteResult = await chain.ainvoke({"question": question})

    # 3. 写入缓存
    _route_cache.set(cache_key, result)
    logger.debug(f"路由结果已缓存: type={result.question_type}, ticker={result.ticker}")

    return result
