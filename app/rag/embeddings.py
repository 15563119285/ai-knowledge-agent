import hashlib
import math
import re

from langchain_core.embeddings import Embeddings

from app.config import settings


class HashingEmbeddings(Embeddings):
    """无外部 Key 时的本地演示向量。

    使用字符 unigram/bigram 哈希到固定维度，能匹配部分关键词，
    但语义泛化能力弱；配置 EMBEDDING_API_KEY 后应切换为真实 Embedding 模型。
    """

    def __init__(self, dim: int = 512):
        self.dim = dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        normalized = (text or "").lower()
        chars = re.findall(r"[\w\u4e00-\u9fff]", normalized)
        tokens = chars + ["".join(pair) for pair in zip(chars, chars[1:])]

        vector = [0.0] * self.dim
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector))
        if norm > 0:
            vector = [value / norm for value in vector]
        return vector


def get_embeddings() -> Embeddings:
    if settings.embedding_api_key:
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            model=settings.embedding_model,
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
        )
    return HashingEmbeddings()
