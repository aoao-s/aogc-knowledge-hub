"""原创的中文友好文本处理：规范化、分块、词项与轻量向量。"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

_CJK_RUN = re.compile(r"[\u3400-\u9fff]+")
_WORD = re.compile(r"[a-z0-9][a-z0-9_+.-]*")
_SENTENCE = re.compile(r"(?<=[。！？!?；;])")


def normalize_text(text: str) -> str:
    """统一换行与空白，但不破坏段落语义。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def tokenize(text: str) -> list[str]:
    """混合英文单词、中文短语与中文二元词项，不依赖外部分词服务。"""
    lowered = normalize_text(text).lower()
    tokens = _WORD.findall(lowered)
    for run in _CJK_RUN.findall(lowered):
        if len(run) == 1:
            tokens.append(run)
            continue
        if len(run) <= 12:
            tokens.append(run)
        tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def chunk_text(text: str, size: int = 520, overlap: int = 80) -> list[str]:
    """优先保留段落，超长段落使用带重叠的滑动窗口。"""
    if size <= 0:
        raise ValueError("分块长度必须大于零")
    if overlap < 0 or overlap >= size:
        raise ValueError("重叠长度必须大于等于零且小于分块长度")

    normalized = normalize_text(text)
    if not normalized:
        return []

    paragraphs = [part.strip() for part in normalized.split("\n\n") if part.strip()]
    chunks: list[str] = []
    buffer = ""

    def flush() -> None:
        nonlocal buffer
        if buffer:
            chunks.append(buffer)
            buffer = ""

    for paragraph in paragraphs:
        if len(paragraph) > size:
            flush()
            start = 0
            step = size - overlap
            while start < len(paragraph):
                piece = paragraph[start : start + size].strip()
                if piece:
                    chunks.append(piece)
                if start + size >= len(paragraph):
                    break
                start += step
            continue
        candidate = f"{buffer}\n\n{paragraph}" if buffer else paragraph
        if buffer and len(candidate) > size:
            flush()
            buffer = paragraph
        else:
            buffer = candidate
    flush()
    return chunks


def hashed_vector(text: str, dimensions: int = 192) -> dict[str, float]:
    """生成稳定、离线、归一化的特征哈希向量，仅用于轻量语义补充。"""
    values: dict[int, float] = {}
    for token, frequency in Counter(tokenize(text)).items():
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        number = int.from_bytes(digest, "big")
        index = number % dimensions
        sign = 1.0 if number & (1 << 8) else -1.0
        values[index] = values.get(index, 0.0) + sign * (1.0 + math.log(frequency))
    norm = math.sqrt(sum(value * value for value in values.values()))
    if norm == 0:
        return {}
    return {str(index): round(value / norm, 8) for index, value in values.items()}


def best_excerpt(text: str, query: str, limit: int = 220) -> str:
    """从证据中选取与问题最相关的句子，保留原文而非编造表述。"""
    without_headings = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    compact = re.sub(r"\s+", " ", without_headings).strip()
    sentences = [part.strip() for part in _SENTENCE.split(compact) if part.strip()]
    if not sentences:
        return compact[:limit]
    query_terms = set(tokenize(query))
    query_terms = {term for term in query_terms if len(term) > 1}

    def score(sentence: str) -> tuple[int, int]:
        terms = set(tokenize(sentence))
        return len(query_terms & terms), -len(sentence)

    ranked = sorted(sentences, key=score, reverse=True)
    selected = [ranked[0]]
    best_score = score(ranked[0])[0]
    for sentence in ranked[1:]:
        sentence_score = score(sentence)[0]
        if sentence_score < max(2, best_score * 0.5):
            break
        if len(selected[0]) + len(sentence) + 1 <= limit:
            selected.append(sentence)
        break
    selected.sort(key=sentences.index)
    excerpt = " ".join(selected)
    if len(excerpt) <= limit:
        return excerpt
    return excerpt[: limit - 1].rstrip() + "…"
