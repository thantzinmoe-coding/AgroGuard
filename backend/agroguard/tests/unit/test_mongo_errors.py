from app.core.config import get_settings
from app.core.mongo import unavailable_detail


def test_atlas_tls_rejection_points_to_network_access() -> None:
    error = Exception(
        "SSL handshake failed: host:27017: [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert"
    )
    assert "Network Access" in unavailable_detail(error)


def test_bad_password_points_to_the_connection_string() -> None:
    assert "AGROGUARD_MONGO_URL" in unavailable_detail(
        Exception("bad auth : Authentication failed.")
    )


def test_local_mongo_suggests_docker(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "mongo_url", "mongodb://localhost:27017")
    assert "docker compose up -d mongo" in unavailable_detail(Exception("connection refused"))


def test_remote_mongo_gets_a_general_hint(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "mongo_url", "mongodb://db.example.net:27017")
    assert unavailable_detail(Exception("timed out")) == (
        "MongoDB is not reachable. Check AGROGUARD_MONGO_URL and your network."
    )
