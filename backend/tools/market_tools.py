"""
市场数据工具模块
封装 yfinance API，提供股票价格、历史数据和基本面分析功能
"""
import yfinance as yf
from langchain_core.tools import tool
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import time
import random

from utils.logger import get_logger
from utils.cache import get_cache
from utils.exceptions import ToolError, DataError

logger = get_logger(__name__)
cache = get_cache()

# 全局变量记录上次API调用时间
_last_api_call_time = 0
MIN_API_INTERVAL = 0.5  # 最小API调用间隔（秒）


def _rate_limit_protect():
    """
    API速率限制保护机制
    确保API调用之间有最小间隔
    """
    global _last_api_call_time
    current_time = time.time()
    if current_time - _last_api_call_time < MIN_API_INTERVAL:
        sleep_time = MIN_API_INTERVAL - (current_time - _last_api_call_time)
        logger.debug(f"速率限制保护：等待 {sleep_time:.2f} 秒")
        time.sleep(sleep_time)
    _last_api_call_time = time.time()


def _retry_with_backoff(func, max_retries=3, base_delay=1):
    """
    带有指数退避的重试装饰器
    用于处理API速率限制
    """
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if "Too Many Requests" in str(e) or "Rate limited" in str(e):
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                    logger.warning(f"遇到速率限制，等待 {delay:.1f} 秒后重试 (尝试 {attempt + 1}/{max_retries})")
                    time.sleep(delay)
                    continue
                else:
                    raise ToolError(f"API速率限制：多次重试后仍无法获取数据。请稍后再试。")
            else:
                raise
    return None


def _get_stock_price_raw(ticker: str) -> str:
    """
    获取股票当前价格及基本信息。
    参数:
        ticker: 股票代码，如 BABA、TSLA、AAPL、600036.SS（沪市）、0700.HK（港股）
    返回:
        包含当前价格、涨跌幅、市值等基本信息的字符串
    """
    cache_key = f"price_{ticker}"
    cached_result = cache.get(cache_key)
    if cached_result:
        logger.debug(f"从缓存获取 {ticker} 价格数据")
        return cached_result

    def _fetch_data():
        _rate_limit_protect()
        logger.info(f"获取 {ticker} 股票价格数据")
        stock = yf.Ticker(ticker)
        info = stock.info
        hist = stock.history(period="2d")

        if hist.empty:
            raise DataError(f"无法获取 {ticker} 的价格数据，请检查股票代码是否正确")

        current_price = float(hist["Close"].iloc[-1])
        prev_price = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else current_price
        change = current_price - prev_price
        change_pct = (change / prev_price * 100) if prev_price != 0 else 0

        currency = info.get("currency", "USD")
        company_name = info.get("longName") or info.get("shortName") or ticker
        market_cap = info.get("marketCap")
        pe_ratio = info.get("trailingPE")
        volume = info.get("volume") or info.get("regularMarketVolume")

        market_cap_str = ""
        if market_cap:
            if market_cap >= 1e12:
                market_cap_str = f"{market_cap/1e12:.2f}T {currency}"
            elif market_cap >= 1e9:
                market_cap_str = f"{market_cap/1e9:.2f}B {currency}"
            else:
                market_cap_str = f"{market_cap/1e6:.2f}M {currency}"

        pe_str = f"{pe_ratio:.2f}" if pe_ratio else "暂无"
        volume_str = f"成交量：{volume:,}" if volume else ""
        
        result = (
            f"【{company_name}（{ticker}）实时行情】\n"
            f"当前价格：{current_price:.2f} {currency}\n"
            f"今日涨跌：{change:+.2f} ({change_pct:+.2f}%)\n"
            f"市值：{market_cap_str or '暂无'}\n"
            f"市盈率(PE)：{pe_str}\n"
            f"{volume_str}"
        )
        result = result.strip()
        cache.set(cache_key, result)
        logger.info(f"成功获取 {ticker} 价格数据")
        return result

    try:
        return _retry_with_backoff(_fetch_data)
    except Exception as e:
        error_msg = f"获取 {ticker} 价格数据失败：{str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e


# LangChain Tool 版本
@tool
def get_stock_price(ticker: str) -> str:
    """
    获取股票当前价格及基本信息。
    参数:
        ticker: 股票代码，如 BABA、TSLA、AAPL、600036.SS（沪市）、0700.HK（港股）
    返回:
        包含当前价格、涨跌幅、市值等基本信息的字符串
    """
    return _get_stock_price_raw(ticker)


def _get_price_history_raw(ticker: str, days: int = 7) -> str:
    """
    获取股票历史价格数据及区间涨跌幅分析。
    参数:
        ticker: 股票代码
        days: 查询天数，默认 7 天，可选 7、14、30、90、180、365
    返回:
        历史价格列表及区间涨跌幅分析
    """
    cache_key = f"history_{ticker}_{days}"
    cached = cache.get(cache_key)
    if cached:
        return cached

    def _fetch_data():
        _rate_limit_protect()
        stock = yf.Ticker(ticker)
        period_map = {7: "7d", 14: "14d", 30: "1mo", 90: "3mo", 180: "6mo", 365: "1y"}
        period = period_map.get(days, f"{days}d")
        hist = stock.history(period=period)

        if hist.empty:
            return f"无法获取 {ticker} 的历史数据。"

        info = stock.info
        currency = info.get("currency", "USD")
        company_name = info.get("longName") or info.get("shortName") or ticker

        start_price = float(hist["Close"].iloc[0])
        end_price = float(hist["Close"].iloc[-1])
        high_price = float(hist["High"].max())
        low_price = float(hist["Low"].min())
        total_change = end_price - start_price
        total_change_pct = (total_change / start_price * 100) if start_price != 0 else 0

        # 趋势判断
        if total_change_pct > 5:
            trend = "上涨"
        elif total_change_pct < -5:
            trend = "下跌"
        else:
            trend = "震荡"

        # 最近几条数据
        recent_rows = hist.tail(min(days, 10))
        price_table = "\n".join(
            f"  {row.name.strftime('%Y-%m-%d')}: {float(row['Close']):.2f} "
            f"({'↑' if float(row['Close']) >= float(hist['Close'].iloc[hist.index.get_loc(row.name)-1]) else '↓'} "
            f"{((float(row['Close']) - float(hist['Close'].iloc[hist.index.get_loc(row.name)-1])) / float(hist['Close'].iloc[hist.index.get_loc(row.name)-1]) * 100):+.2f}%)"
            if hist.index.get_loc(row.name) > 0 else
            f"  {row.name.strftime('%Y-%m-%d')}: {float(row['Close']):.2f}"
            for _, row in recent_rows.iterrows()
        )

        result = (
            f"【{company_name}（{ticker}）近 {days} 天行情】\n"
            f"区间起始价：{start_price:.2f} {currency}\n"
            f"区间终止价：{end_price:.2f} {currency}\n"
            f"区间最高价：{high_price:.2f} {currency}\n"
            f"区间最低价：{low_price:.2f} {currency}\n"
            f"区间涨跌幅：{total_change:+.2f} ({total_change_pct:+.2f}%)\n"
            f"趋势判断：{trend}\n\n"
            f"近期收盘价明细：\n{price_table}"
        )
        cache.set(cache_key, result)
        return result

    try:
        return _retry_with_backoff(_fetch_data)
    except Exception as e:
        error_msg = f"获取 {ticker} 历史数据失败：{str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e


# LangChain Tool 版本
@tool
def get_price_history(ticker: str, days: int = 7) -> str:
    """
    获取股票历史价格数据及区间涨跌幅分析。
    参数:
        ticker: 股票代码
        days: 查询天数，默认 7 天，可选 7、14、30、90、180、365
    返回:
        历史价格列表及区间涨跌幅分析
    """
    return _get_price_history_raw(ticker, days)


def _get_stock_fundamentals_raw(ticker: str) -> str:
    """
    获取股票基本面数据，包括财务指标、估值指标等。
    参数:
        ticker: 股票代码
    返回:
        基本面数据字符串
    """
    cache_key = f"fundamentals_{ticker}"
    cached = cache.get(cache_key)
    if cached:
        return cached

    def _fetch_data():
        _rate_limit_protect()
        stock = yf.Ticker(ticker)
        info = stock.info

        company_name = info.get("longName") or info.get("shortName") or ticker
        currency = info.get("currency", "USD")
        sector = info.get("sector", "暂无")
        industry = info.get("industry", "暂无")

        # 估值指标
        pe = info.get("trailingPE")
        forward_pe = info.get("forwardPE")
        pb = info.get("priceToBook")
        ps = info.get("priceToSalesTrailing12Months")
        peg = info.get("pegRatio")

        # 盈利指标
        eps = info.get("trailingEps")
        revenue = info.get("totalRevenue")
        gross_margin = info.get("grossMargins")
        profit_margin = info.get("profitMargins")
        roe = info.get("returnOnEquity")

        def fmt_num(v, unit="", pct=False):
            if v is None:
                return "暂无"
            if pct:
                return f"{v*100:.2f}%"
            if isinstance(v, float) or isinstance(v, int):
                if abs(v) >= 1e9:
                    return f"{v/1e9:.2f}B {unit}"
                elif abs(v) >= 1e6:
                    return f"{v/1e6:.2f}M {unit}"
                return f"{v:.2f} {unit}"
            return str(v)

        result = (
            f"【{company_name}（{ticker}）基本面数据】\n"
            f"行业：{sector} / {industry}\n\n"
            f"── 估值指标 ──\n"
            f"市盈率(PE-TTM)：{fmt_num(pe)}\n"
            f"前瞻市盈率：{fmt_num(forward_pe)}\n"
            f"市净率(PB)：{fmt_num(pb)}\n"
            f"市销率(PS)：{fmt_num(ps)}\n"
            f"PEG：{fmt_num(peg)}\n\n"
            f"── 盈利指标 ──\n"
            f"每股收益(EPS)：{fmt_num(eps, currency)}\n"
            f"总营收：{fmt_num(revenue, currency)}\n"
            f"毛利率：{fmt_num(gross_margin, pct=True)}\n"
            f"净利率：{fmt_num(profit_margin, pct=True)}\n"
            f"净资产收益率(ROE)：{fmt_num(roe, pct=True)}\n"
        )
        cache.set(cache_key, result)
        return result

    try:
        return _retry_with_backoff(_fetch_data)
    except Exception as e:
        error_msg = f"获取 {ticker} 基本面数据失败：{str(e)}"
        logger.error(error_msg)
        raise ToolError(error_msg) from e


# LangChain Tool 版本
@tool
def get_stock_fundamentals(ticker: str) -> str:
    """
    获取股票基本面数据，包括财务指标、估值指标等。
    参数:
        ticker: 股票代码
    返回:
        基本面数据字符串
    """
    return _get_stock_fundamentals_raw(ticker)
