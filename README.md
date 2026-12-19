# 智能数据问答 / 客服 Agent

基于 **FastAPI + LangChain + RAG + Chroma + Function Calling** 的校园交易智能客服，可检索知识库，并调用 Java 后端商品、订单接口。

## 功能

- 知识库文档加载、切分、向量化和持久化检索。
- 回答返回引用来源，便于核对。
- Function Calling 工具：
  - 搜索商品；
  - 查询商品详情；
  - 查询买入/卖出订单；
  - 按订单号查询订单。
- FastAPI 接口、跨域配置和简易聊天页面。
- 未配置大模型 Key 时提供规则兜底，未连接 Java 后端时返回内置演示数据，方便先跑通。
- 支持上传 `.md/.txt` 文档并写入向量库。

## 目录

```text
03-qa-agent/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── agent.py             # RAG、Function Calling、兜底逻辑
│   ├── config.py            # 环境变量配置
│   ├── schemas.py           # 请求响应模型
│   ├── rag/                 # 文档切分、Embedding、向量库
│   └── tools/               # Java 后端接口客户端与工具定义
├── knowledge/               # 初始知识库
├── scripts/ingest.py        # 重建向量索引
├── static/index.html        # 聊天演示页
├── requirements.txt
└── .env.example
```

## 启动

要求 Python 3.11+。

```powershell
cd 03-qa-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env
python scripts/ingest.py
uvicorn app.main:app --reload --port 8000
```

访问：

- 聊天页面：http://localhost:8000/
- Swagger 文档：http://localhost:8000/docs

## 环境变量

| 变量 | 说明 |
|---|---|
| `LLM_API_KEY` | OpenAI 兼容大模型 Key；为空时使用规则兜底。 |
| `LLM_BASE_URL` | 大模型接口地址，可替换为 DeepSeek、豆包等兼容接口。 |
| `LLM_MODEL` | 模型名称。 |
| `EMBEDDING_API_KEY` | Embedding Key；为空时使用本地字符哈希向量，仅适合演示。 |
| `EMBEDDING_BASE_URL` | Embedding 接口地址。 |
| `EMBEDDING_MODEL` | Embedding 模型名。 |
| `JAVA_API_BASE` | Java 后端地址，默认 `http://localhost:8080`。 |
| `RETRIEVAL_K` | 检索片段数量，默认 4。 |

## 与 Java 后端联调

1. 先启动 `01-campus-trade`，默认运行在 `8080`。
2. 用户通过 Java 登录接口获取 JWT。
3. 调用 Agent 聊天接口时传入 `token`：

```json
{
  "message": "查询我的买入订单",
  "token": "Java 登录返回的 JWT"
}
```

Agent 会调用：

```text
GET /api/products?keyword=...
GET /api/products/{id}
GET /api/orders?role=buyer|seller
```

查询个人订单时会携带 `Authorization: Bearer <token>`。

## 接口示例

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"下单后商品为什么被锁定？"}'
```

重建知识库：

```bash
curl -X POST http://localhost:8000/api/knowledge/rebuild
```

上传知识文档：

```bash
curl -X POST http://localhost:8000/api/knowledge/upload \
  -F "file=@FAQ.md"
```

## 简历表达

- 基于 RAG 实现文档加载、切分、向量化、相似度检索和带来源回答。
- 使用 Function Calling 封装商品搜索、订单查询等后端工具，支持 Agent 自动选择工具并处理工具返回。
- 使用 FastAPI 提供聊天、知识库重建和文档上传接口，并通过 JWT 透传与 Java Spring Boot 后端联调。
- 设计无大模型 Key 的规则兜底和无 Java 服务的 Mock 数据，保证演示链路可运行。

## 生产改进

- 将本地哈希向量替换为真实 Embedding，向量库可迁移到 Milvus、PGVector。
- 增加对话历史持久化、会话管理和敏感词/权限控制。
- 工具调用增加参数校验、超时、重试、审计日志和限流。
- 对知识库增加文档版本、更新时间、权限范围和增量索引。
