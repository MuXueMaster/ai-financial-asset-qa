"""
RAG 链模块
整合向量检索、Web 搜索和大模型生成，实现检索增强生成
LLM 实例通过 llm_manager 单例复用
"""
from typing import AsyncGenerator, List
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.documents import Document

from knowledge.vectorstore import similarity_search
from tools.search_tools import web_search
from prompts.rag_prompt import get_rag_prompt
from core.llm_manager import get_rag_llm
from utils.logger import get_logger
from utils.exceptions import RAGError

logger = get_logger(__name__)


def _format_docs(docs: List[Document]) -> str:
    """
    格式化检索到的文档片段

    Args:
        docs: 检索到的文档列表

    Returns:
        str: 格式化后的文档内容
    """
    if not docs:
        logger.debug("向量检索未返回相关文档")
        return "（知识库中未找到相关内容）"

    logger.debug(f"格式化 {len(docs)} 个检索文档")
    parts = []

    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "知识库")
        h1 = doc.metadata.get("h1", "")
        h2 = doc.metadata.get("h2", "")
        section = " > ".join(filter(None, [h1, h2]))

        if section:
            header = f"[知识库文档 {i}] 来自《{source}》{section}"
        else:
            header = f"[知识库文档 {i}] 来自《{source}》"

        parts.append(f"{header}\n{doc.page_content}")

    formatted = "\n\n---\n\n".join(parts)
    logger.debug(f"文档格式化完成，总长度: {len(formatted)} 字符")
    return formatted


def _build_history_messages(history: list) -> list:
    """
    将历史对话转为 LangChain 消息列表

    Args:
        history: 历史对话列表

    Returns:
        list: LangChain 消息列表
    """
    messages = []
    recent_history = history[-6:]
    logger.debug(f"构建历史消息，使用最近 {len(recent_history)} 条消息")

    for msg in recent_history:
        if msg.role == "user":
            messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            messages.append(AIMessage(content=msg.content))

    return messages


async def run_rag_chain(
    question: str,
    history: list,
) -> AsyncGenerator[dict, None]:
    """
    执行 RAG 问答链，流式返回结果（独立入口，兼容非 LangGraph 调用路径）

    Args:
        question: 用户问题
        history: 历史对话列表

    Yields:
        dict: 流式事件数据

    流式事件类型：
      - {"type": "token", "data": "..."}  逐 token 文本
      - {"type": "sources", "data": [...]} 文档来源信息
      - {"type": "source_type", "data": "rag"} 数据来源标识
      - {"type": "step", "data": "..."} 执行步骤提示

    Raises:
        RAGError: RAG 链执行失败
    """
    try:
        logger.info(f"开始执行 RAG 链: {question[:50]}...")

        # 1. 向量检索
        yield {"type": "step", "data": "正在检索知识库..."}
        docs = similarity_search(question, k=4)
        logger.info(f"向量检索返回 {len(docs)} 个文档片段")

        # 2. Web 搜索补充（知识库片段不足时）
        web_context = ""
        if len(docs) < 2:
            yield {"type": "step", "data": "正在进行 Web 搜索补充..."}
            try:
                web_result = web_search.invoke(question)
                web_context = f"\n\n---\n\n[Web 搜索结果]\n{web_result}"
                logger.info("Web 搜索补充完成")
            except Exception as e:
                logger.warning(f"Web 搜索失败，继续使用知识库: {str(e)}")
                web_context = ""

        # 3. 组装上下文
        rag_context = _format_docs(docs) + web_context

        # 4. 发送来源元数据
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

        yield {"type": "source_type", "data": "rag" if not web_context else "hybrid"}
        yield {"type": "sources", "data": source_list}

        # 5. LLM 流式生成（复用单例）
        llm = get_rag_llm()
        prompt = get_rag_prompt()

        try:
            formatted = prompt.format_messages(context=rag_context, question=question)
        except Exception:
            formatted_text = prompt.format(context=rag_context, question=question)
            formatted = [{"role": "system", "content": formatted_text}]

        history_msgs = _build_history_messages(history)
        if history_msgs:
            if isinstance(formatted, list):
                formatted = [formatted[0]] + history_msgs + [formatted[-1]] if len(formatted) > 1 else history_msgs
            else:
                formatted = history_msgs

        yield {"type": "step", "data": "正在生成回答..."}

        async for chunk in llm.astream(formatted):
            if hasattr(chunk, 'content') and chunk.content:
                yield {"type": "token", "data": chunk.content}
            elif isinstance(chunk, str):
                yield {"type": "token", "data": chunk}

    except Exception as e:
        logger.error(f"RAG 链执行失败: {str(e)}")
        raise RAGError(f"RAG 链执行失败: {str(e)}")
