"""Signed, stateless verification tokens printed as QR codes on documents.

A token carries a compact JSON payload and an HMAC-SHA256 signature made with
the application SECRET_KEY. Nothing is stored when a document is issued: the
public verify endpoint checks the signature, then re-reads the facts from the
database so a forged or outdated document is visible.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import date
from typing import Any, Optional

from app.core.config import settings

# Document type codes kept short so the QR stays small.
ADMISSION = "AL"
CERTIFICATE = "CE"
REPORT_CARD = "RC"
TRANSCRIPT = "TR"
INVOICE = "IN"
RECEIPT = "RE"

TYPE_NAMES = {
    ADMISSION: "ADMISSION_LETTER",
    CERTIFICATE: "CERTIFICATE",
    REPORT_CARD: "REPORT_CARD",
    TRANSCRIPT: "TRANSCRIPT",
    INVOICE: "INVOICE",
    RECEIPT: "RECEIPT",
}

_SIGNATURE_BYTES = 12


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(body: str) -> str:
    key = f"documents:{settings.SECRET_KEY}".encode("utf-8")
    digest = hmac.new(key, body.encode("ascii"), hashlib.sha256).digest()
    return _b64(digest[:_SIGNATURE_BYTES])


def make_token(doc_type: str, school_id: int, record_id: int, **extra: Any) -> str:
    payload: dict[str, Any] = {"t": doc_type, "s": school_id, "r": record_id, "d": date.today().isoformat()}
    payload.update({key: value for key, value in extra.items() if value is not None})
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    return f"{body}.{_sign(body)}"


def read_token(token: str) -> Optional[dict[str, Any]]:
    """The payload when the signature is valid, otherwise None."""
    if not token or token.count(".") != 1 or len(token) > 600:
        return None
    body, signature = token.split(".")
    if not hmac.compare_digest(signature, _sign(body)):
        return None
    try:
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("t") not in TYPE_NAMES:
        return None
    return payload


def verify_url(tenant_code: str, token: str) -> str:
    """Public page the QR opens: {FRONTEND_URL}/{tenant_code}/verify/{token}.

    The tenant code scopes the lookup to one institution; the API refuses a
    token whose school does not own that code.
    """
    from urllib.parse import quote

    return f"{settings.FRONTEND_URL.rstrip('/')}/{quote(tenant_code, safe='')}/verify/{token}"
