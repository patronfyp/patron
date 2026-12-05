"""Errors services raise; app/main.py turns each into `{detail, code}` (STANDARDS.md §3.7)."""


class AppError(Exception):
    """Base for every error we raise deliberately."""

    status_code = 500
    code = "internal_error"

    def __init__(self, detail: str) -> None:
        self.detail = detail
        # Extra response headers, e.g. Retry-After on a 429.
        self.headers: dict[str, str] = {}
        # Extra fields for the response body, e.g. the saved copy on a 409.
        self.extra: dict[str, object] = {}
        super().__init__(detail)


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"


class TooManyRequestsError(AppError):
    status_code = 429
    code = "too_many_requests"

    def __init__(self, detail: str, retry_after: int | None = None) -> None:
        super().__init__(detail)
        if retry_after is not None:
            self.headers["Retry-After"] = str(retry_after)


class ServiceUnavailableError(AppError):
    """An outside service we depend on (e.g. the email provider) failed."""

    status_code = 503
    code = "service_unavailable"


class AiUnavailableError(ServiceUnavailableError):
    """No AI answer right now: no key, the model is down, or its answer was
    unusable. Its own code so the frontend can say "AI is unavailable" and keep
    the rest of the page working (ADR 0027)."""

    code = "ai_unavailable"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnprocessableError(AppError):
    """The request was well-formed but breaks a business rule."""

    status_code = 422
    code = "unprocessable"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"
