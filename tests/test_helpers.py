def extract_frog_url(payload: dict) -> str | None:
    return payload.get("url")


def test_extract_frog_url_returns_url():
    assert extract_frog_url({"url": "https://example.com/frog.png"}) == "https://example.com/frog.png"


def test_extract_frog_url_handles_missing_key():
    assert extract_frog_url({}) is None
