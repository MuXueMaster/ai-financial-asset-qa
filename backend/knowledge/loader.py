"""
知识库文档加载模块
负责加载、分块和索引 Markdown 文档
"""
import os
from pathlib import Path
from typing import List, Optional
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from knowledge.vectorstore import upsert_documents, get_collection_count, reset_vectorstore
from config import get_settings
from utils.logger import get_logger
from utils.exceptions import KnowledgeBaseError

logger = get_logger(__name__)


def load_markdown_docs(docs_dir: str) -> List[Document]:
    """
    加载目录下所有 Markdown 文档，按标题层级分块
    
    Args:
        docs_dir: 文档目录路径
        
    Returns:
        List[Document]: 分块后的文档列表
        
    Raises:
        KnowledgeBaseError: 加载失败
    """
    docs_path = Path(docs_dir)
    if not docs_path.exists():
        logger.warning(f"文档目录不存在: {docs_dir}")
        return []

    logger.info(f"开始加载文档目录: {docs_dir}")
    
    # 配置 Markdown 分割器
    headers_to_split_on = [
        ("#", "h1"),
        ("##", "h2"),
        ("###", "h3"),
    ]
    md_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False,
    )

    # 配置文本分割器
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=80,
        separators=["\n\n", "\n", "。", "；", " "],
    )

    all_chunks: List[Document] = []
    md_files = list(docs_path.glob("*.md"))
    
    if not md_files:
        logger.warning(f"目录中未找到 Markdown 文件: {docs_dir}")
        return []

    logger.info(f"找到 {len(md_files)} 个 Markdown 文件")

    for md_file in md_files:
        try:
            logger.debug(f"处理文件: {md_file.name}")
            content = md_file.read_text(encoding="utf-8")
            
            # 按标题分块
            header_chunks = md_splitter.split_text(content)
            logger.debug(f"文件 {md_file.name} 按标题分为 {len(header_chunks)} 块")
            
            # 对过长的 chunk 再次切分
            for chunk in header_chunks:
                sub_chunks = text_splitter.split_documents([chunk])
                
                for i, sub in enumerate(sub_chunks):
                    # 添加元数据
                    sub.metadata["source"] = md_file.name
                    sub.metadata["chunk_id"] = f"{md_file.stem}_{len(all_chunks)}_{i}"
                    all_chunks.append(sub)
            
        except Exception as e:
            logger.error(f"处理文件 {md_file.name} 失败: {str(e)}")
            continue

    logger.info(f"文档加载完成，共生成 {len(all_chunks)} 个文档块")
    return all_chunks


def load_and_index(force_reload: bool = False) -> int:
    """
    加载知识库文档并索引到向量数据库
    
    Args:
        force_reload: 是否强制重新索引
        
    Returns:
        int: 索引的文档数量
        
    Raises:
        KnowledgeBaseError: 索引失败
    """
    try:
        # 检查现有文档数量
        count = get_collection_count()
        
        if count > 0 and not force_reload:
            logger.info(f"知识库已存在 {count} 个文档片段，跳过重新索引")
            return count

        if force_reload:
            logger.info("强制重新索引，清空现有向量库")
            reset_vectorstore()

        # 加载文档
        settings = get_settings()
        docs_dir = os.path.abspath(settings.knowledge_docs_dir)
        
        if not os.path.exists(docs_dir):
            logger.warning(f"知识库目录不存在，自动创建: {docs_dir}")
            os.makedirs(docs_dir, exist_ok=True)
            return 0

        chunks = load_markdown_docs(docs_dir)

        if not chunks:
            logger.warning(f"未找到任何知识库文档，路径：{docs_dir}")
            return 0

        # 索引文档
        indexed = upsert_documents(chunks)
        logger.info(f"成功索引 {indexed} 个文档片段到向量数据库")
        
        return indexed

    except Exception as e:
        error_msg = f"知识库索引失败: {str(e)}"
        logger.error(error_msg)
        raise KnowledgeBaseError(error_msg) from e


def get_knowledge_stats() -> dict:
    """
    获取知识库统计信息
    
    Returns:
        dict: 统计信息
    """
    try:
        count = get_collection_count()
        settings = get_settings()
        docs_dir = settings.knowledge_docs_dir
        
        if os.path.exists(docs_dir):
            md_files = list(Path(docs_dir).glob("*.md"))
            file_count = len(md_files)
        else:
            file_count = 0
            
        return {
            "document_count": file_count,
            "chunk_count": count,
            "docs_dir": docs_dir
        }
        
    except Exception as e:
        logger.error(f"获取知识库统计失败: {str(e)}")
        return {
            "document_count": 0,
            "chunk_count": 0,
            "docs_dir": "unknown"
        }
