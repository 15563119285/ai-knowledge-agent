import json
import re
from typing import Any

from app.config import settings
from app.rag.vector_store import get_vector_store
from app.schemas import ChatRequest, ChatResponse, Source, ToolCallRecord
from app.tools.business_tools import STATUS_TEXT, TOOL_SCHEMAS, execute_tool, extract_order_no


def retrieve_sources(query: str) -> tuple[list[Source], str | None]:
    try:
        vector_store = get_vector_store()
        pairs = vector_store.similarity_search_with_score(query, k=settings.retrieval_k)
        sources: list[Source] = []
        for document, distance in pairs:
            snippet = document.page_content.strip().replace("\n", " ")
            if len(snippet) > 280:
                snippet = snippet[:280] + "..."
            sources.append(
                Source(
                    title=document.metadata.get("source", "知识库文档"),
                    snippet=snippet,
                    score=round(1.0 / (1.0 + float(distance)), 4),
                )
            )
        return sources, None
    except Exception as ex:
        return [], str(ex)


def build_context(sources: list[Source]) -> str:
    if not sources:
        return "未检索到相关知识库片段。"
    return "\n\n".join(f"[{index + 1}] 来源：{source.title}\n{source.snippet}"
                       for index, source in enumerate(sources))


def extract_product_keyword(message: str) -> str:
    text = message
    patterns = [
        r".*?(?:有没有|是否有|想找|找一下|搜索|查询|看看|推荐)(.*?)(?:商品|价格|多少钱|链接|呢|吗|？|\?|$)",
        r"(.*?)(?:多少钱|价格|怎么卖|商品).*",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match and match.group(1).strip():
            text = match.group(1)
            break

    stop_words = ["帮我", "请问", "一下", "有没有", "搜索", "查询", "找一下", "看看",
                  "商品", "二手", "价格", "多少钱", "相关", "的", "吗", "呢", "？", "?"]
    for word in stop_words:
        text = text.replace(word, " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text or message.strip()


def format_products(result: dict[str, Any]) -> str:
    records = result.get("records", [])
    if not records:
        return "暂时没有找到匹配商品，可以换个关键词，例如“教材”“键盘”“头盔”。"

    lines = ["为你找到以下商品："]
    for product in records[:5]:
        lines.append(
            f"- {product.get('title')}：¥{product.get('price')}，"
            f"卖家：{product.get('sellerName', '未知')}，商品ID：{product.get('id')}"
        )
    if result.get("source") == "mock":
        lines.append("\n当前 Java 后端未连接，以上为内置演示数据。")
    return "\n".join(lines)


def format_order(result: dict[str, Any]) -> str:
    if result.get("need_login"):
        return result.get("message", "查询订单前请先登录。")

    order = result.get("order")
    if not order:
        return result.get("message", "没有查询到对应订单，请确认订单号是否正确。")

    status = STATUS_TEXT.get(order.get("status"), "未知状态")
    return (
        f"订单 {order.get('orderNo')} 当前状态为：{status}。\n"
        f"商品：{order.get('productTitle')}，金额：¥{order.get('amount')}，"
        f"买家：{order.get('buyerName')}，卖家：{order.get('sellerName')}。"
    )


async def rule_based_answer(message: str, token: str | None) -> tuple[str, list[ToolCallRecord]]:
    tool_records: list[ToolCallRecord] = []
    order_no = extract_order_no(message)

    wants_order = bool(order_no) or ("订单" in message and any(word in message for word in ["查", "状态", "进度", "到哪"]))
    if wants_order:
        if order_no:
            arguments = {"order_no": order_no}
            result = await execute_tool("get_order", arguments, token)
            tool_records.append(ToolCallRecord(name="get_order", arguments=arguments, result=result))
            return format_order(result), tool_records

        if "我的订单" in message or "订单列表" in message or "所有订单" in message:
            role = "seller" if "卖出" in message or "卖家" in message else "buyer"
            arguments = {"role": role}
            result = await execute_tool("list_orders", arguments, token)
            tool_records.append(ToolCallRecord(name="list_orders", arguments=arguments, result=result))
            records = result.get("records", [])
            if result.get("need_login"):
                return result.get("message", "请先登录。"), tool_records
            if not records:
                return "当前没有订单。", tool_records
            lines = [f"共找到 {len(records)} 笔订单："]
            for order in records[:10]:
                lines.append(
                    f"- {order.get('orderNo')}｜{order.get('productTitle')}｜"
                    f"¥{order.get('amount')}｜{STATUS_TEXT.get(order.get('status'), '未知')}"
                )
            return "\n".join(lines), tool_records

        return "请提供完整订单号，例如 T20261219001，我才能帮你查询订单状态。", tool_records

    product_intent = any(word in message for word in [
        "商品", "二手", "价格", "多少钱", "有没有", "搜索", "找一下", "推荐", "买什么"
    ]) or extract_product_keyword(message) != message

    if product_intent:
        keyword = extract_product_keyword(message)
        arguments = {"keyword": keyword}
        result = await execute_tool("search_products", arguments, token)
        tool_records.append(ToolCallRecord(name="search_products", arguments=arguments, result=result))
        return format_products(result), tool_records

    return "", tool_records


async def llm_answer(request: ChatRequest, sources: list[Source]) -> tuple[str, list[ToolCallRecord]]:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.2,
    )
    bound_llm = llm.bind_tools(TOOL_SCHEMAS)

    system_prompt = (
        "你是校园二手交易平台的智能客服。请优先依据检索到的知识库回答；"
        "涉及实时商品、订单时必须调用工具，不能编造订单或商品数据。"
        "回答使用简洁中文，引用知识库时用 [1]、[2] 标注来源。\n\n"
        f"知识库片段：\n{build_context(sources)}"
    )

    messages: list[Any] = [SystemMessage(content=system_prompt)]
    for item in (request.history or [])[-6:]:
        role = item.get("role")
        content = item.get("content", "")
        messages.append(HumanMessage(content=content) if role == "user" else AIMessage(content=content))
    messages.append(HumanMessage(content=request.message))

    records: list[ToolCallRecord] = []
    for _ in range(4):
        ai_message = await bound_llm.ainvoke(messages)
        messages.append(ai_message)

        tool_calls = getattr(ai_message, "tool_calls", None) or []
        if not tool_calls:
            return str(ai_message.content), records

        for call in tool_calls:
            name = call["name"]
            arguments = call.get("args", {})
            result = await execute_tool(name, arguments, request.token)
            records.append(ToolCallRecord(name=name, arguments=arguments, result=result))
            messages.append(ToolMessage(
                content=json.dumps(result, ensure_ascii=False, default=str),
                tool_call_id=call["id"],
            ))

    return "工具调用轮次超过限制，请换一个更具体的问题。", records


async def answer_question(request: ChatRequest) -> ChatResponse:
    sources, retrieval_error = retrieve_sources(request.message)

    tool_records: list[ToolCallRecord] = []
    mode = "rule-fallback"

    if settings.llm_api_key:
        try:
            answer, tool_records = await llm_answer(request, sources)
            mode = "llm-function-calling"
        except Exception as ex:
            fallback_answer, tool_records = await rule_based_answer(request.message, request.token)
            answer = fallback_answer or (
                f"大模型调用失败，已切换规则兜底：{ex}\n\n"
                + knowledge_answer(sources, retrieval_error)
            )
            mode = "rule-fallback-after-llm-error"
    else:
        tool_answer, tool_records = await rule_based_answer(request.message, request.token)
        answer = tool_answer or knowledge_answer(sources, retrieval_error)

    return ChatResponse(answer=answer, mode=mode, sources=sources, tool_calls=tool_records)


def knowledge_answer(sources: list[Source], retrieval_error: str | None) -> str:
    if sources:
        top = sources[0]
        return (
            "根据校园交易知识库：\n"
            f"{top.snippet}\n\n"
            f"来源：{top.title}"
        )
    if retrieval_error:
        return (
            "知识库尚未初始化或向量库不可用。请先运行 "
            "`python scripts/ingest.py` 导入文档。\n"
            f"错误信息：{retrieval_error}"
        )
    return "暂未在知识库中找到相关内容。你可以询问商品搜索、下单、取消订单或交易流程问题。"
