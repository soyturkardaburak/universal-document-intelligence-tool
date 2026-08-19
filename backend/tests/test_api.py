def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llm_enabled"] is False


def test_requires_api_key(client):
    response = client.get("/v1/documents")
    assert response.status_code == 401


def test_upload_summarize_classify_ask_compare(client, auth_headers, sample_invoice, sample_contract, sample_csv):
    invoice = client.post(
        "/v1/documents",
        headers=auth_headers,
        files={"file": ("invoice.txt", sample_invoice, "text/plain")},
    )
    assert invoice.status_code == 201, invoice.text
    invoice_id = invoice.json()["id"]
    assert invoice.json()["word_count"] > 10

    summary = client.post(f"/v1/documents/{invoice_id}/summarize", headers=auth_headers, json={"style": "brief"})
    assert summary.status_code == 200
    assert summary.json()["engine"] == "heuristic"
    assert summary.json()["result"]["bullets"]

    extracted = client.post(f"/v1/documents/{invoice_id}/extract", headers=auth_headers)
    assert extracted.status_code == 200
    assert "regex_entities" in extracted.json()["result"]

    classified = client.post(f"/v1/documents/{invoice_id}/classify", headers=auth_headers)
    assert classified.status_code == 200
    assert classified.json()["result"]["label"] == "invoice"

    asked = client.post(
        f"/v1/documents/{invoice_id}/ask",
        headers=auth_headers,
        json={"question": "What is the amount due?"},
    )
    assert asked.status_code == 200
    assert asked.json()["result"]["answer"]

    structured = client.post(
        f"/v1/documents/{invoice_id}/structured",
        headers=auth_headers,
        json={"instruction": "Pull invoice fields"},
    )
    assert structured.status_code == 200
    assert "values" in structured.json()["result"]

    contract = client.post(
        "/v1/documents",
        headers=auth_headers,
        files={"file": ("contract.txt", sample_contract, "text/plain")},
    )
    contract_id = contract.json()["id"]
    compared = client.post(
        "/v1/compare",
        headers=auth_headers,
        json={"left_id": invoice_id, "right_id": contract_id},
    )
    assert compared.status_code == 200
    assert "similarity" in compared.json()["result"]

    listed = client.get("/v1/documents", headers=auth_headers)
    assert listed.json()["total"] == 2

    sheet = client.post(
        "/v1/documents",
        headers=auth_headers,
        files={"file": ("employees.csv", sample_csv, "text/csv")},
    )
    tables = client.post(f"/v1/documents/{sheet.json()['id']}/tables", headers=auth_headers)
    assert tables.status_code == 200
    assert tables.json()["result"]["table_count"] >= 1

    deleted = client.delete(f"/v1/documents/{invoice_id}", headers=auth_headers)
    assert deleted.status_code == 204
