"""Satu pintu jawaban error: kode stabil, kalimat untuk pengguna, ID permintaan, dan field yang ditolak bila ada."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import messages
from app.core.request_id import current_request_id

BAD_REQUEST = 400
UNAUTHENTICATED = 401
FORBIDDEN = 403
NOT_FOUND = 404
CONFLICT = 409
PRECONDITION_FAILED = 412
PRECONDITION_REQUIRED = 428
TOO_MANY_REQUESTS = 429
SERVER_ERROR = 500
BAD_GATEWAY = 502
SERVICE_UNAVAILABLE = 503

_CODE_BY_STATUS = {
    BAD_REQUEST: "BAD_REQUEST",
    UNAUTHENTICATED: "UNAUTHENTICATED",
    FORBIDDEN: "FORBIDDEN",
    NOT_FOUND: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    CONFLICT: "CONFLICT",
    PRECONDITION_FAILED: "PRECONDITION_FAILED",
    413: "PAYLOAD_TOO_LARGE",
    PRECONDITION_REQUIRED: "PRECONDITION_REQUIRED",
    TOO_MANY_REQUESTS: "TOO_MANY_REQUESTS",
    SERVER_ERROR: "INTERNAL_ERROR",
    BAD_GATEWAY: "UPSTREAM_FAILED",
    SERVICE_UNAVAILABLE: "UNAVAILABLE",
}
_SENTENCE_BY_STATUS = {
    UNAUTHENTICATED: messages.SIGN_IN_REQUIRED,
    FORBIDDEN: messages.PERMISSION_DENIED,
    NOT_FOUND: messages.NOT_FOUND,
    405: messages.NOT_FOUND,
    413: messages.TOO_LARGE,
    TOO_MANY_REQUESTS: messages.TOO_MANY,
}


def error_content(status: int, detail: str, code: str | None = None, fields: dict[str, str] | None = None) -> dict[str, object]:
    content: dict[str, object] = {"code": code or _CODE_BY_STATUS.get(status, f"HTTP_{status}"), "detail": detail, "request_id": current_request_id()}
    if fields:
        content["fields"] = fields
    return content


class DomainError(Exception):
    """Aturan bisnis yang menolak permintaan; `code` adalah kontrak untuk klien dan tidak pernah berubah arti."""

    def __init__(self, message: str, status: int = BAD_REQUEST, code: str | None = None, field: str | None = None, retry_after_seconds: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.field = field
        self.retry_after_seconds = retry_after_seconds


async def domain_refused(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, DomainError)  # didaftarkan hanya untuk DomainError
    fields = {error.field: error.message} if error.field else None
    headers = {"Retry-After": str(error.retry_after_seconds)} if error.retry_after_seconds is not None else None
    return JSONResponse(error_content(error.status, error.message, error.code, fields), status_code=error.status, headers=headers)


async def framework_refused(_: Request, error: Exception) -> JSONResponse:
    """Penolakan bawaan kerangka kerja diganti kalimat kita; teks bahasa Inggris kerangka kerja tidak sampai ke pengguna."""
    assert isinstance(error, StarletteHTTPException)  # didaftarkan hanya untuk HTTPException
    sentence = _SENTENCE_BY_STATUS.get(error.status_code, messages.REQUEST_INVALID)
    return JSONResponse(error_content(error.status_code, sentence), status_code=error.status_code, headers=getattr(error, "headers", None))


async def validation_failed(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # didaftarkan hanya untuk RequestValidationError
    fields: dict[str, str] = {}
    for item in error.errors()[:20]:
        location = [str(part) for part in item.get("loc", ()) if part not in ("body", "query", "path")]
        if location:
            fields.setdefault(".".join(location), messages.FIELD_INVALID)
    return JSONResponse(error_content(BAD_REQUEST, messages.REQUEST_INVALID, "VALIDATION_FAILED", fields), status_code=BAD_REQUEST)


async def unexpected_failure(request: Request, _: Exception) -> JSONResponse:
    """Kegagalan tak terduga sudah dicatat uvicorn beserta jejaknya; pengguna hanya menerima kalimat dan ID permintaan."""
    content = error_content(SERVER_ERROR, messages.UNEXPECTED)
    content["request_id"] = request.scope.get("state", {}).get("request_id", "")
    return JSONResponse(content, status_code=SERVER_ERROR)
