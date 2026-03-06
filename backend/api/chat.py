"""
聊天 API 端点
驱动 LangGraph 状态图执行，将图事件转换为 SSE 流式输出
SSE 事件格式与原版完全向后兼容，前端无需任何修改
"""
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json

from core.graph import run_graph_stream
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] | None = []
    session_id: str | None = None


async def generate_stream(request: ChatRequest):
    """
    核心流式生成逻辑。
    驱动 LangGraph 图执行（路由→工具调用→LLM生成），将图事件映射为 SSE 格式。

    SSE 事件类型（与原版完全兼容）：
      data: {"type": "route",       "data": {...}}   路由分类结果
      data: {"type": "step",        "data": "..."}   执行步骤提示
      data: {"type": "tool_call",   "data": {...}}   工具调用信息
      data: {"type": "tool_result", "data": "..."}   工具返回摘要
      data: {"type": "source_type", "data": "..."}   来源类型
      data: {"type": "sources",     "data": [...]}   RAG 文档来源
      data: {"type": "token",       "data": "..."}   LLM 逐 token 输出
      data: {"type": "error",       "data": "..."}   错误信息
      data: {"type": "done"}                         流结束标记
    """
    try:
        async for event in run_graph_stream(
            question=request.message,
            history=request.history or [],
        ):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        # 正常结束标记
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    except Exception as e:
        logger.error(f"generate_stream 顶层异常: {e}", exc_info=True)
        error_event = {"type": "error", "data": str(e), "error_code": "STREAM_ERROR"}
        yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"


@router.post("/chat")
async def chat_stream(request: ChatRequest):
    return StreamingResponse(
        generate_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
