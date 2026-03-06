"""
LLM 实例统一管理模块
通过单例模式复用 ChatOpenAI 实例，消除每次请求重建的开销
"""
from functools import lru_cache
from langchain_openai import ChatOpenAI
from config import get_settings


@lru_cache(maxsize=1)
def get_router_llm() -> ChatOpenAI:
    """
    获取路由分类 LLM 单例（temperature=0，无需 streaming）

    Returns:
        ChatOpenAI: 路由分类模型实例
    """
    settings = get_settings()
    return ChatOpenAI(
        model=settings.router_model,
        openai_api_key=settings.openai_api_key,
        openai_api_base=settings.openai_base_url,
        temperature=0,
        streaming=False,
    )


@lru_cache(maxsize=1)
def get_agent_llm() -> ChatOpenAI:
    """
    获取市场分析 Agent LLM 单例（temperature=0.2，streaming=True）

    Returns:
        ChatOpenAI: Agent 分析模型实例
    """
    settings = get_settings()
    return ChatOpenAI(
        model=settings.agent_model,
        openai_api_key=settings.openai_api_key,
        openai_api_base=settings.openai_base_url,
        temperature=0.2,
        streaming=True,
    )


@lru_cache(maxsize=1)
def get_rag_llm() -> ChatOpenAI:
    """
    获取 RAG 问答 LLM 单例（temperature=0.3，streaming=True）

    Returns:
        ChatOpenAI: RAG 问答模型实例
    """
    settings = get_settings()
    return ChatOpenAI(
        model=settings.rag_model,
        openai_api_key=settings.openai_api_key,
        openai_api_base=settings.openai_base_url,
        temperature=0.3,
        streaming=True,
    )


def warmup_llm_instances() -> None:
    """
    应用启动时预热所有 LLM 实例（触发 lru_cache 填充）
    调用后三个实例将被缓存，后续请求直接复用。
    """
    get_router_llm()
    get_agent_llm()
    get_rag_llm()
