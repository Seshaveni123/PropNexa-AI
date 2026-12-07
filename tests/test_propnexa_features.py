from fastapi.testclient import TestClient


def test_quote_calculator_tiers_and_annual_discount(test_client) -> None:
    client = test_client[0]

    starter = client.post(
        "/api/quotes/calculate",
        json={"seats": 3, "monthly_conversations": 500, "billing_cycle": "monthly"},
    )
    assert starter.status_code == 200
    assert starter.json()["recommended_tier"] == "Starter"
    assert starter.json()["monthly_price_usd"] == 299
    assert starter.json()["discount_percent"] == 0

    growth_annual = client.post(
        "/api/quotes/calculate",
        json={"seats": 12, "monthly_conversations": 2000, "billing_cycle": "annual"},
    )
    assert growth_annual.status_code == 200
    data = growth_annual.json()
    assert data["recommended_tier"] == "Growth"
    assert data["discount_percent"] == 15
    assert data["monthly_price_usd"] == 764
    assert data["roi_multiple"] > 1.0


def test_knowledge_upload_and_reject_invalid_extension(test_client, tmp_path) -> None:
    client, _app, settings, _ = test_client
    settings.knowledge_base_dir = str(tmp_path / "kb")

    bad_ext = client.post(
        "/api/knowledge/upload",
        json={"filename": "malware.exe", "content": "bad"},
    )
    assert bad_ext.status_code == 400

    good_upload = client.post(
        "/api/knowledge/upload",
        json={
            "filename": "PropNexa_battlecard.md",
            "content": "# Competitor Battlecard\nPropNexa AI offers native Gemini 3.5 Flash Lite tool calling and FAISS RAG.",
        },
    )
    assert good_upload.status_code == 201
    assert good_upload.json()["filename"] == "PropNexa_battlecard.md"
    assert good_upload.json()["indexed_chunks"] >= 1
