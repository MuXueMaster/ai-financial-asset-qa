"""
搜索工具模块
封装 DuckDuckGo API，提供新闻搜索和 Web 搜索功能
"""
from langchain_core.tools import tool
from duckduckgo_search import DDGS
from typing import Optional, List, Dict

from utils.logger import get_logger
from utils.exceptions import ToolError

logger = get_logger(__name__)


def _ddg_search(query: str, max_results: int = 5, timelimit: Optional[str] = None) -> List[Dict]:
    """
    内部 DuckDuckGo 搜索函数
    
    Args:
        query: 搜索查询词
        max_results: 最大结果数量
        timelimit: 时间限制
        
    Returns:
        List[Dict]: 搜索结果列表
        
    Raises:
        ToolError: 搜索失败
    """
    logger.debug(f"执行 DuckDuckGo 搜索: {query}")
    results = []
    
    try:
        with DDGS() as ddgs:
            search_kwargs = {"keywords": query, "max_results": max_results}
            if timelimit:
                search_kwargs["timelimit"] = timelimit
            
            for r in ddgs.text(**search_kwargs):
                results.append(r)
                
        logger.debug(f"搜索返回 {len(results)} 个结果")
        return results
        
    except Exception as e:
        error_msg = f"DuckDuckGo 搜索失败: {str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e


@tool
def search_stock_news(ticker: str, company_name: str = "") -> str:
    """
    搜索指定股票的近期新闻，用于分析涨跌原因和市场情绪
    
    Args:
        ticker: 股票代码，如 BABA、TSLA
        company_name: 公司名称（可选），如 阿里巴巴、特斯拉
        
    Returns:
        str: 近期相关新闻摘要
        
    Raises:
        ToolError: 搜索工具失败
    """
    query = f"{ticker} {company_name} stock news" if company_name else f"{ticker} stock news"
    
    try:
        logger.info(f"搜索 {ticker} 股票新闻")
        
        # 首先尝试搜索最近一个月的新闻
        results = _ddg_search(query, max_results=5, timelimit="m")
        
        # 如果没有结果，尝试不限制时间
        if not results:
            logger.debug(f"限时搜索无结果，尝试全时域搜索")
            results = _ddg_search(query, max_results=5)

        if not results:
            logger.warning(f"未找到 {ticker} 的近期新闻")
            return f"未找到 {ticker} 的近期新闻。"

        # 格式化新闻结果
        news_items = []
        for i, r in enumerate(results[:5], 1):
            title = r.get("title", "无标题")
            body = r.get("body", "")[:200]
            href = r.get("href", "")
            news_items.append(f"{i}. {title}\n   摘要：{body}...\n   来源：{href}")

        result = f"【{ticker} 近期相关新闻】\n\n" + "\n\n".join(news_items)
        logger.info(f"成功获取 {ticker} 新闻，共 {len(news_items)} 条")
        return result

    except Exception as e:
        error_msg = f"搜索 {ticker} 新闻失败：{str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e


@tool
def web_search(query: str) -> str:
    """
    通用 Web 搜索，用于补充金融知识问答中无法从知识库获取的最新信息
    
    Args:
        query: 搜索查询词
        
    Returns:
        str: 搜索结果摘要
        
    Raises:
        ToolError: 搜索工具失败
    """
    try:
        logger.info(f"执行 Web 搜索: {query}")
        results = _ddg_search(query, max_results=4)
        
        if not results:
            logger.warning(f"未找到关于 '{query}' 的搜索结果")
            return f"未找到关于 '{query}' 的搜索结果。"

        # 格式化搜索结果
        items = []
        for i, r in enumerate(results[:4], 1):
            title = r.get("title", "无标题")
            body = r.get("body", "")[:300]
            href = r.get("href", "")
            items.append(f"{i}. {title}\n   {body}...\n   来源：{href}")

        result = f"【Web 搜索结果：{query}】\n\n" + "\n\n".join(items)
        logger.info(f"Web 搜索完成，返回 {len(items)} 个结果")
        return result

    except Exception as e:
        error_msg = f"Web 搜索失败：{str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e
