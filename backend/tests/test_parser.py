from app.services.parser import parse_bytes


def test_parse_plain_text():
    parsed = parse_bytes("note.txt", b"Hello Universal Document Intelligence.\nSecond line.")
    assert "Hello Universal Document Intelligence." in parsed.text
    assert parsed.page_count == 1


def test_parse_csv_tables():
    payload = b"name,amount\nAda,10\nLinus,20\n"
    parsed = parse_bytes("sheet.csv", payload)
    assert parsed.tables
    assert parsed.tables[0]["headers"] == ["name", "amount"]
    assert parsed.tables[0]["row_count"] == 2


def test_parse_json():
    parsed = parse_bytes("data.json", b'{"title": "Policy", "status": "active"}')
    assert "Policy" in parsed.text
    assert parsed.extra["json"]["status"] == "active"
