from aogc_hub.text import best_excerpt, chunk_text, hashed_vector, normalize_text, tokenize


def test_chinese_tokens_keep_phrase_and_bigrams():
    tokens = tokenize("混合检索。Hybrid Retrieval")
    assert "混合检索" in tokens
    assert "混合" in tokens
    assert "hybrid" in tokens


def test_long_text_chunks_have_overlap():
    text = "知屿" * 180
    chunks = chunk_text(text, size=100, overlap=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 100 for chunk in chunks)
    assert chunks[0][-20:] == chunks[1][:20]


def test_paragraphs_are_normalized_and_preserved():
    text = normalize_text("第一段\r\n\r\n\r\n第二段")
    assert text == "第一段\n\n第二段"
    assert chunk_text(text, size=100) == [text]


def test_vector_is_normalized_and_stable():
    left = hashed_vector("证据优先")
    right = hashed_vector("证据优先")
    assert left == right
    assert abs(sum(value * value for value in left.values()) - 1) < 0.0001


def test_excerpt_prefers_relevant_sentence():
    excerpt = best_excerpt("这是无关句。混合检索融合两种排名。", "如何融合检索")
    assert "混合检索" in excerpt
