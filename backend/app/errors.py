import re

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
}

_FIELD_CODES = {
    "missing": "required",
    "int_type": "invalid_number",
    "int_parsing": "invalid_number",
    "int_from_float": "invalid_number",
    "greater_than": "too_small",
    "literal_error": "invalid_choice",
    "string_too_short": "too_short",
    "string_too_long": "too_long",
    "string_pattern_mismatch": "invalid_format",
}

_TOKEN = re.compile(r"^[a-z][a-z0-9_]*$")


def error_body(code: str, message: str, field_errors: list | None = None) -> dict:
    return {"code": code, "message": message, "fieldErrors": field_errors or []}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, field_errors=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field_errors = field_errors or []


async def api_error_handler(request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message, exc.field_errors),
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    code = detail if _TOKEN.match(detail) else _STATUS_CODES.get(exc.status_code, "error")
    body = error_body(code, detail)
    body["detail"] = detail
    return JSONResponse(
        status_code=exc.status_code,
        content=body,
        headers=getattr(exc, "headers", None),
    )


async def validation_handler(request: Request, exc: RequestValidationError):
    field_errors = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ())]
        if loc and loc[0] in ("body", "query", "path", "header"):
            loc = loc[1:]
        err_type = err.get("type", "invalid")
        field_errors.append(
            {
                "field": ".".join(loc) or "body",
                "code": _FIELD_CODES.get(err_type, err_type),
                "message": err.get("msg", "Invalid value"),
            }
        )
    return JSONResponse(
        status_code=422,
        content=error_body("validation_error", "Some fields are invalid", field_errors),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_handler)
