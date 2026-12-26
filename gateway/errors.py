from fastapi import Request
from fastapi.responses import JSONResponse


class GatewayError(Exception):
    """Gateway-level failure rendered as an OpenAI-style error body."""

    def __init__(self, status_code: int, message: str, type_: str, code: str):
        self.status_code = status_code
        self.message = message
        self.type = type_
        self.code = code
        super().__init__(message)


def gateway_error_handler(_request: Request, exc: GatewayError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"message": exc.message, "type": exc.type, "code": exc.code}},
    )
