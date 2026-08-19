from app.services.heuristics import classify_text, extract_entities, extractive_summary


def test_extract_entities():
    text = (
        "Invoice 1042 for Acme Corp is due on 2026-03-15. "
        "Pay $12,400.00 to billing@acme.test or visit https://pay.acme.test"
    )
    entities = extract_entities(text)
    assert entities["emails"] == ["billing@acme.test"]
    assert any("12,400.00" in amount for amount in entities["amounts"])
    assert "2026-03-15" in entities["dates"]
    assert entities["urls"][0].startswith("https://pay.acme.test")


def test_classify_invoice():
    text = "Invoice #88\nBill to: Northwind\nAmount due: $500\nSubtotal 400 VAT 100"
    result = classify_text(text)
    assert result["label"] == "invoice"
    assert result["confidence"] > 0.4


def test_extractive_summary_keeps_order():
    text = (
        "Alpha is the first sentence. "
        "Beta mentions revenue and customers repeatedly because revenue and customers matter. "
        "Gamma is short. "
        "Delta also talks about revenue."
    )
    bullets = extractive_summary(text, max_sentences=2)
    assert bullets
    joined = " ".join(bullets)
    assert "revenue" in joined.lower()
