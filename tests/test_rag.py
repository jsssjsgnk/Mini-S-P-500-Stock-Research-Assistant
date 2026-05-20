from app.rag import is_placeholder_text, load_markdown_document, retrieve_relevant_chunks


def test_retrieve_profile_chunks():
    chunks = retrieve_relevant_chunks("NVDA", "What are the risks?", "en", doc_type="profile")

    assert len(chunks) > 0
    assert any("risk" in chunk.text.lower() for chunk in chunks)


def test_retrieve_research_note_chunks():
    chunks = retrieve_relevant_chunks("NVDA", "What is the industry context?", "en", doc_type="research_notes")

    assert len(chunks) > 0
    assert any("industry" in chunk.text.lower() for chunk in chunks)


def test_markdown_fallback_to_english_for_unknown_language():
    text = load_markdown_document("NVDA", "fr", doc_type="profile")

    assert "# Nvidia" in text or "# NVIDIA" in text


def test_retrieve_returns_empty_list_for_missing_document():
    assert retrieve_relevant_chunks("NOTREAL", "What are the risks?", "en", doc_type="profile") == []


def test_placeholder_text_detection():
    assert is_placeholder_text("Verified local text is not available and requires manual verification.") is True
    assert is_placeholder_text("所选公司的已验证本地公司文本资料暂不可用。") is True
    assert is_placeholder_text("選択した企業の検証済みローカル企業テキストデータは利用できません。") is True
    assert is_placeholder_text("This is a normal educational company summary.") is False
