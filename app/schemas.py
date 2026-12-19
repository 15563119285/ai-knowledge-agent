from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户问题")
    token: str | None = Field(None, description="Java 后端 JWT，查询个人订单时传入")
    history: list[dict[str, str]] | None = Field(None, description="可选历史消息")


class Source(BaseModel):
    title: str
    snippet: str
    score: float | None = None


class ToolCallRecord(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: Any


class ChatResponse(BaseModel):
    answer: str
    mode: str
    sources: list[Source] = []
    tool_calls: list[ToolCallRecord] = []
