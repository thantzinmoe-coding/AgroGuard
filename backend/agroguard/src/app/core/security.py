"""Cryptographic helpers for password hashing, JWT access/refresh tokens, and reviewer keys."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError, UnauthorizedError

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32

TokenType = Literal["access", "refresh"]


@dataclass(frozen=True)
class TokenPayload:
    user_id: int
    jti: str
    token_type: TokenType
    iat: int
    exp: int
    version: int = 0
    name: str | None = None

    @property
    def remaining_ttl_seconds(self) -> int:
        return max(0, self.exp - int(time.time()))


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = _unb64(parts[4])
        expected = _unb64(parts[5])
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Dummy hash used to equalize verification timing when an email is not found.
_DUMMY_PASSWORD_HASH = hash_password("agroguard-timing-pad-not-a-real-secret")


def dummy_verify_password(password: str) -> None:
    verify_password(password, _DUMMY_PASSWORD_HASH)


def _secret() -> bytes:
    secret = get_settings().jwt_secret
    if secret is None:
        raise ServiceUnavailableError("Sign-in is not configured.")
    return secret.get_secret_value().encode()


def _sign_jwt(
    *,
    user_id: int,
    token_type: TokenType,
    ttl_seconds: int,
    version: int = 0,
    name: str | None = None,
) -> tuple[str, TokenPayload]:
    now = int(time.time())
    exp = now + ttl_seconds
    jti = uuid.uuid4().hex
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claims: dict[str, object] = {
        "sub": str(user_id),
        "jti": jti,
        "type": token_type,
        "ver": version,
        "iat": now,
        "exp": exp,
    }
    if name:
        claims["name"] = name
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    signature = hmac.new(_secret(), f"{header}.{body}".encode(), hashlib.sha256).digest()
    token = f"{header}.{body}.{_b64(signature)}"
    payload = TokenPayload(
        user_id=user_id,
        jti=jti,
        token_type=token_type,
        iat=now,
        exp=exp,
        version=version,
        name=name,
    )
    return token, payload


def sign_access_token(
    user_id: int,
    name: str | None = None,
    *,
    version: int = 0,
) -> tuple[str, TokenPayload]:
    ttl_seconds = get_settings().jwt_access_ttl_minutes * 60
    return _sign_jwt(
        user_id=user_id,
        token_type="access",
        ttl_seconds=ttl_seconds,
        version=version,
        name=name,
    )


def sign_refresh_token(
    user_id: int,
    name: str | None = None,
    *,
    version: int = 0,
) -> tuple[str, TokenPayload]:
    ttl_seconds = get_settings().jwt_refresh_ttl_days * 24 * 60 * 60
    return _sign_jwt(
        user_id=user_id,
        token_type="refresh",
        ttl_seconds=ttl_seconds,
        version=version,
        name=name,
    )


def sign_token(user_id: int, name: str | None = None, *, version: int = 0) -> str:
    """Convenience helper returning a signed access JWT."""
    token, _ = sign_access_token(user_id, name=name, version=version)
    return token


def decode_token(
    token: str,
    *,
    expected_type: TokenType = "access",
) -> TokenPayload:
    invalid = UnauthorizedError("Invalid token.")
    parts = token.split(".")
    if len(parts) != 3:
        raise invalid
    header, body, signature = parts
    expected_sig = hmac.new(_secret(), f"{header}.{body}".encode(), hashlib.sha256).digest()
    try:
        if not hmac.compare_digest(expected_sig, _unb64(signature)):
            raise invalid
        if json.loads(_unb64(header)).get("alg") != "HS256":
            raise invalid
        claims = json.loads(_unb64(body))
        token_type = claims.get("type", "access")
        if token_type != expected_type:
            raise invalid
        exp = int(claims["exp"])
        if exp < time.time():
            raise UnauthorizedError("Token expired.")
        user_id = int(claims["sub"])
        jti = str(claims.get("jti") or "")
        if not jti:
            raise invalid
        return TokenPayload(
            user_id=user_id,
            jti=jti,
            token_type=token_type,
            iat=int(claims.get("iat", 0)),
            exp=exp,
            version=int(claims.get("ver", 0)),
            name=claims.get("name"),
        )
    except UnauthorizedError:
        raise
    except (ValueError, KeyError, TypeError) as error:
        raise invalid from error


def verify_token(token: str) -> int:
    return decode_token(token, expected_type="access").user_id


def extract_bearer_token(authorization: str | None) -> str | None:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def verify_review_token(supplied_token: str | None) -> None:
    expected = get_settings().review_token
    if expected is None or not expected.get_secret_value():
        raise ServiceUnavailableError(
            "Photo review is off: set AGROGUARD_REVIEW_TOKEN on the server to turn it on."
        )
    if supplied_token is None or not hmac.compare_digest(
        supplied_token, expected.get_secret_value()
    ):
        raise UnauthorizedError("That review token is not right.")
