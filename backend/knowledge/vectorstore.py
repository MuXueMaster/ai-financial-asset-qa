"""
向量存储模块
封装 ChromaDB，提供文档向量化和相似度检索功能
"""
import os
from typing import List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document

from config import get_settings
from utils.logger import get_logger
from utils.exceptions import KnowledgeBaseError

logger = get_logger(__name__)

# 全局向量存储实例
_vectorstore: Optional[Chroma] = None
COLLECTION_NAME = "financial_knowledge"


def _get_embeddings() -> OpenAIEmbeddings:
    settings = get_settings()
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        openai_api_key=settings.openai_api_key,
        openai_api_base=settings.openai_base_url,
    )


def get_vectorstore() -> Chroma:
    """
    获取或初始化向量存储（懒加载单例）
    
    Returns:
        Chroma: 向量存储实例
        
    Raises:
        KnowledgeBaseError: 初始化失败
    """
    global _vectorstore
    
    if _vectorstore is None:
        try:
            logger.info("初始化向量存储")
            settings = get_settings()
            persist_dir = os.path.abspath(settings.chroma_persist_dir)
            os.makedirs(persist_dir, exist_ok=True)

            _vectorstore = Chroma(
                collection_name=COLLECTION_NAME,
                embedding_function=_get_embeddings(),
                persist_directory=persist_dir,
            )
            logger.info(f"向量存储初始化完成，数据目录: {persist_dir}")
            
        except Exception as e:
            error_msg = f"向量存储初始化失败: {str(e)}"
            logger.error(error_msg)
            raise KnowledgeBaseError(error_msg) from e
    
    return _vectorstore


def upsert_documents(documents: List[Document]) -> int:
    """
    向向量库中插入或更新文档
    
    Args:
        documents: 文档列表
        
    Returns:
        int: 成功写入的文档数量
        
    Raises:
        KnowledgeBaseError: 写入失败
    """
    try:
        logger.info(f"向向量库写入 {len(documents)} 个文档")
        vs = get_vectorstore()
        
        # 生成文档ID
        ids = [
            doc.metadata.get("chunk_id", f"chunk_{i}") 
            for i, doc in enumerate(documents)
        ]
        
        # 写入文档
        vs.add_documents(documents=documents, ids=ids)
        logger.info(f"成功写入 {len(documents)} 个文档到向量库")
        
        return len(documents)
        
    except Exception as e:
        error_msg = f"文档写入失败: {str(e)}"
        logger.error(error_msg)
        raise KnowledgeBaseError(error_msg) from e


def similarity_search(query: str, k: int = 4) -> List[Document]:
    """
    向量相似度搜索
    
    Args:
        query: 查询文本
        k: 返回结果数量
        
    Returns:
        List[Document]: 最相关的文档片段
        
    Raises:
        KnowledgeBaseError: 搜索失败
    """
    try:
        logger.debug(f"执行相似度搜索: {query[:50]}..., k={k}")
        vs = get_vectorstore()
        results = vs.similarity_search(query, k=k)
        logger.debug(f"相似度搜索返回 {len(results)} 个结果")
        return results
        
    except Exception as e:
        error_msg = f"相似度搜索失败: {str(e)}"
        logger.error(error_msg)
        raise KnowledgeBaseError(error_msg) from e


def get_collection_count() -> int:
    """
    获取向量库中的文档数量
    
    Returns:
        int: 文档数量
    """
    try:
        vs = get_vectorstore()
        count = vs._collection.count()
        logger.debug(f"向量库文档数量: {count}")
        return count
        
    except Exception as e:
        logger.error(f"获取文档数量失败: {str(e)}")
        return 0


def reset_vectorstore() -> None:
    """
    重置向量存储（清空所有数据）
    
    Raises:
        KnowledgeBaseError: 重置失败
    """
    global _vectorstore
    
    try:
        logger.warning("重置向量存储，清空所有数据")
        vs = get_vectorstore()
        vs.delete_collection()
        
        # 重置全局实例
        _vectorstore = None
        logger.info("向量存储重置完成")
        
    except Exception as e:
        error_msg = f"向量存储重置失败: {str(e)}"
        logger.error(error_msg)
        raise KnowledgeBaseError(error_msg) from e
