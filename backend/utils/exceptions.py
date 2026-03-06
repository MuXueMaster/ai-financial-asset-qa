"""
自定义异常模块
定义项目中使用的自定义异常类
"""


class FinancialQAException(Exception):
    """Financial QA 系统基础异常类"""

    def __init__(self, message: str, error_code: str = None):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class ConfigurationError(FinancialQAException):
    """配置错误异常"""
    pass


class ModelError(FinancialQAException):
    """模型调用错误异常"""
    pass


class DataError(FinancialQAException):
    """数据处理错误异常"""
    pass


class ToolError(FinancialQAException):
    """工具调用错误异常"""
    pass


class KnowledgeBaseError(FinancialQAException):
    """知识库错误异常"""
    pass


class RouterError(FinancialQAException):
    """路由分类错误异常"""
    pass


class AgentError(FinancialQAException):
    """Agent 执行错误异常"""
    pass


class RAGError(FinancialQAException):
    """RAG 链错误异常"""
    pass


class GraphError(FinancialQAException):
    """
    LangGraph 图执行错误异常
    用于标识图节点内部的结构化错误，支持 error_code 区分错误类型：
      - ROUTER_ERROR      : 路由节点异常
      - TICKER_NOT_FOUND  : 无法识别股票代码
      - AGENT_LLM_ERROR   : Agent 节点 LLM 调用失败
      - RAG_ERROR         : RAG 节点检索或生成失败
      - RAG_LLM_ERROR     : RAG 节点 LLM 调用失败
      - STREAM_ERROR      : 流式输出层异常
      - UNKNOWN_ERROR     : 未分类错误
    """
    pass
