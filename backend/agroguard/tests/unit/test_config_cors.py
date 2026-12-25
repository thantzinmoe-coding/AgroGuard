import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('["https://a.pages.dev"]', ["https://a.pages.dev"]),
        ('["https://a.pages.dev/", "http://localhost:5173"]',
         ["https://a.pages.dev", "http://localhost:5173"]),
        ("https://a.pages.dev", ["https://a.pages.dev"]),
        ("https://a.pages.dev/", ["https://a.pages.dev"]),
        ("https://a.pages.dev, https://b.pages.dev", ["https://a.pages.dev", "https://b.pages.dev"]),
        ("[https://a.pages.dev]", ["https://a.pages.dev"]),
        ('"https://a.pages.dev"', ["https://a.pages.dev"]),
    ],
)
def test_cors_origins_accepts_json_and_plain_values(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: list[str]
) -> None:
    monkeypatch.setenv("AGROGUARD_CORS_ORIGINS", raw)
    assert Settings(_env_file=None).cors_origins == expected
