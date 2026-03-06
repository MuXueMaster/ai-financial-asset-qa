"""
应用配置模块
提供系统配置管理和环境变量处理
"""
import os
from pathlib import Path
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent


class Settings(BaseSettings):
    """应用设置类，管理所有配置项"""
    
    # OpenAI 配置
    openai_api_key: str = Field(..., description="OpenAI API 密钥")
    openai_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI API 基础 URL"
    )

    # 模型配置
    router_model: str = Field(
        default="gpt-4o-mini",
        description="路由分类模型"
    )
    agent_model: str = Field(
        default="gpt-4o-mini", 
        description="Agent 处理模型"
    )
    rag_model: str = Field(
        default="gpt-4o-mini",
        description="RAG 问答模型"
    )
    embedding_model: str = Field(
        default="text-embedding-3-small",
        description="文本嵌入模型"
    )

    # 数据库配置
    chroma_persist_dir: str = Field(
        default=str(PROJECT_ROOT / "data" / "chroma_db"),
        description="ChromaDB 数据持久化目录"
    )
    
    # 知识库配置
    knowledge_docs_dir: str = Field(
        default=str(PROJECT_ROOT / "data" / "knowledge_base"),
        description="知识库文档目录"
    )

    # 服务器配置
    host: str = Field(default="0.0.0.0", description="服务器主机")
    port: int = Field(default=8000, description="服务器端口")
    debug: bool = Field(default=False, description="调试模式")
    log_level: str = Field(default="INFO", description="日志级别")

    # 缓存配置
    enable_cache: bool = Field(default=True, description="是否启用缓存")
    cache_ttl: int = Field(default=300, description="缓存TTL（秒）")

    model_config = {
        "env_file": str(PROJECT_ROOT / "backend" / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore"
    }

    def __repr__(self) -> str:
        """返回配置信息的字符串表示（隐藏敏感信息）"""
        safe_config = self.model_dump()
        if "openai_api_key" in safe_config:
            safe_config["openai_api_key"] = "***" + safe_config["openai_api_key"][-4:]
        return f"Settings({safe_config})"


@lru_cache()
def get_settings() -> Settings:
    """
    获取应用设置实例（单例模式）
    
    Returns:
        Settings: 配置实例
    """
    return Settings()


# 环境验证
def validate_environment() -> bool:
    """
    验证环境配置是否完整
    
    Returns:
        bool: 配置是否有效
    """
    settings = get_settings()
    
    required_fields = ["openai_api_key"]
    for field in required_fields:
        if not getattr(settings, field):
            print(f"❌ 缺少必需的环境变量: {field}")
            return False
    
    # 验证目录存在
    directories = [
        settings.chroma_persist_dir,
        settings.knowledge_docs_dir
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print("[OK] 环境配置验证通过")
    return True
