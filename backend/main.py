"""
Financial Asset QA System - FastAPI 主程序
基于大模型的金融资产问答系统后端服务
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings, validate_environment
from api.chat import router as chat_router

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    启动时初始化必要的组件
    """
    logger.info("🚀 启动 Financial Asset QA System...")
    
    # 验证环境配置
    if not validate_environment():
        logger.error("❌ 环境配置验证失败，服务启动终止")
        raise RuntimeError("环境配置验证失败")
    
    # 预热 LLM 单例（触发 lru_cache，消除首次请求的实例创建延迟）
    try:
        from core.llm_manager import warmup_llm_instances
        logger.info("🔥 正在预热 LLM 实例...")
        warmup_llm_instances()
        logger.info("✅ LLM 实例预热完成（router/agent/rag 三个实例已就绪）")
    except Exception as e:
        logger.warning(f"⚠️ LLM 实例预热失败（不影响服务启动）: {e}")

    # 预热 LangGraph 状态图（触发 build_graph lru_cache，编译图结构）
    try:
        from core.graph import build_graph
        logger.info("🗺️ 正在编译 LangGraph 状态图...")
        _ = build_graph()
        logger.info("✅ LangGraph 状态图编译完成")
    except Exception as e:
        logger.warning(f"⚠️ LangGraph 图预热失败（不影响服务启动）: {e}")

    # 初始化知识库
    try:
        from knowledge.loader import load_and_index
        logger.info("📚 正在初始化 RAG 知识库...")
        load_and_index()
        logger.info("✅ 知识库初始化完成")
    except Exception as e:
        logger.error(f"❌ 知识库初始化失败: {e}")
        # 不终止服务，允许后续手动重试

    logger.info("🎉 系统启动完成，准备接收请求")
    yield
    
    # 关闭时清理
    logger.info("🛑 正在关闭服务...")


def create_app() -> FastAPI:
    """
    创建 FastAPI 应用实例
    
    Returns:
        FastAPI: 配置好的应用实例
    """
    settings = get_settings()
    
    app = FastAPI(
        lifespan=lifespan,
        title="Financial Asset QA System",
        description="基于 LangChain 和大模型的金融资产智能问答系统",
        version="1.2.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    
    # CORS 配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境应限制具体域名
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )
    
    # 注册路由
    app.include_router(chat_router, prefix="/api", tags=["聊天"])
    
    return app


# 创建应用实例
app = create_app()


@app.get("/health", tags=["系统"])
async def health_check() -> Dict[str, Any]:
    """
    健康检查端点
    
    Returns:
        Dict[str, Any]: 服务状态信息
    """
    return {
        "status": "ok",
        "service": "financial-asset-qa-system",
        "version": "1.2.0",
        "message": "服务运行正常"
    }


@app.get("/", tags=["系统"], include_in_schema=False)
async def root() -> Dict[str, str]:
    """
    根端点重定向到文档
    
    Returns:
        Dict[str, str]: 重定向信息
    """
    return {
        "message": "欢迎使用 Financial Asset QA System",
        "docs": "/docs",
        "health": "/health"
    }


if __name__ == "__main__":
    import uvicorn
    
    settings = get_settings()
    
    logger.info(f"🌟 启动服务器: {settings.host}:{settings.port}")
    logger.info(f"📖 API 文档: http://{settings.host}:{settings.port}/docs")
    
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )
