import re
from typing import Any

import httpx

from app.config import settings

MOCK_PRODUCTS = [
    {"id": 1, "title": "Java 后端学习教材套装", "price": 69.0, "status": 1, "sellerName": "演示同学"},
    {"id": 2, "title": "机械键盘 87 键", "price": 129.0, "status": 1, "sellerName": "演示同学"},
    {"id": 3, "title": "公路车骑行头盔 M 码", "price": 45.0, "status": 1, "sellerName": "演示同学"},
    {"id": 4, "title": "宿舍桌面收纳架", "price": 15.9, "status": 1, "sellerName": "演示同学"},
]

MOCK_ORDERS = [
    {
        "id": 1,
        "orderNo": "T20261219001",
        "productTitle": "Java 后端学习教材套装",
        "amount": 69.0,
        "status": 1,
        "buyerName": "student01",
        "sellerName": "演示同学",
        "remark": "校内自提",
    }
]

STATUS_TEXT = {1: "待确认", 2: "已完成", 3: "已取消"}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": "根据关键词搜索校园二手商品，例如教材、键盘、头盔。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "商品关键词"},
                },
                "required": ["keyword"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_detail",
            "description": "根据商品 ID 查询商品详情。",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {"type": "integer", "description": "商品 ID"},
                },
                "required": ["product_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_orders",
            "description": "查询当前用户的买入或卖出订单，需要登录 JWT。",
            "parameters": {
                "type": "object",
                "properties": {
                    "role": {"type": "string", "enum": ["buyer", "seller"], "description": "买入或卖出"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": "根据订单号查询订单详情，需要登录 JWT。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_no": {"type": "string", "description": "订单号，例如 T20261219001"},
                },
                "required": ["order_no"],
            },
        },
    },
]


class JavaBackendClient:
    def __init__(self, token: str | None = None):
        self.base_url = settings.java_api_base.rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    async def search_products(self, keyword: str) -> dict[str, Any]:
        if self.base_url:
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.get(
                        f"{self.base_url}/api/products",
                        params={"keyword": keyword, "size": 10},
                    )
                    response.raise_for_status()
                    body = response.json()
                    return {"source": "java-api", "records": body.get("data", {}).get("records", [])}
            except Exception as ex:
                api_error = str(ex)
        else:
            api_error = "JAVA_API_BASE 未配置"

        keyword_lower = keyword.lower()
        records = [
            p for p in MOCK_PRODUCTS
            if keyword_lower in p["title"].lower()
        ]
        return {
            "source": "mock",
            "warning": f"Java 后端不可用，返回内置演示数据：{api_error}",
            "records": records,
        }

    async def get_product_detail(self, product_id: int) -> dict[str, Any]:
        if self.base_url:
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.get(f"{self.base_url}/api/products/{product_id}")
                    response.raise_for_status()
                    return {"source": "java-api", "product": response.json().get("data")}
            except Exception as ex:
                api_error = str(ex)
        else:
            api_error = "JAVA_API_BASE 未配置"

        product = next((p for p in MOCK_PRODUCTS if p["id"] == product_id), None)
        return {"source": "mock", "warning": api_error, "product": product}

    async def list_orders(self, role: str = "buyer") -> dict[str, Any]:
        if not self.token:
            if not self.base_url:
                return {"source": "mock", "records": MOCK_ORDERS, "notice": "未传 JWT，返回演示订单"}
            return {"need_login": True, "message": "查询个人订单需要先登录并传入 JWT"}

        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(
                f"{self.base_url}/api/orders",
                params={"role": role, "page": 1, "size": 50},
                headers=self._headers(),
            )
            response.raise_for_status()
            body = response.json()
            return {"source": "java-api", "records": body.get("data", {}).get("records", [])}

    async def get_order(self, order_no: str) -> dict[str, Any]:
        if not self.token and not self.base_url:
            order = next((o for o in MOCK_ORDERS if o["orderNo"] == order_no), None)
            return {"source": "mock", "order": order}

        if not self.token:
            return {"need_login": True, "message": "查询订单需要先登录并传入 JWT"}

        for role in ("buyer", "seller"):
            result = await self.list_orders(role)
            for order in result.get("records", []):
                if order.get("orderNo") == order_no:
                    return {"source": "java-api", "order": order}
        return {"source": "java-api", "order": None, "message": "未找到匹配订单"}


async def execute_tool(name: str, arguments: dict[str, Any], token: str | None) -> dict[str, Any]:
    client = JavaBackendClient(token)

    if name == "search_products":
        return await client.search_products(str(arguments.get("keyword", "")))
    if name == "get_product_detail":
        return await client.get_product_detail(int(arguments.get("product_id", 0)))
    if name == "list_orders":
        return await client.list_orders(str(arguments.get("role", "buyer")))
    if name == "get_order":
        return await client.get_order(str(arguments.get("order_no", "")))

    return {"error": f"未知工具：{name}"}


def extract_order_no(text: str) -> str | None:
    match = re.search(r"T\d{8,}", text, flags=re.IGNORECASE)
    return match.group(0).upper() if match else None
