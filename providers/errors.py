"""User-safe provider errors. Never include raw provider bodies or secrets."""
from __future__ import annotations


class ProviderError(Exception):
    kind = "error"
    transient = False

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class MissingCredentials(ProviderError):
    kind = "missing_key"


class InvalidKey(ProviderError):
    kind = "invalid_key"  # 401 / 403


class ModelUnavailable(ProviderError):
    kind = "model_unavailable"  # 404


class RateLimited(ProviderError):
    kind = "rate_limited"  # 429
    transient = True


class Overloaded(ProviderError):
    kind = "overloaded"  # 503
    transient = True


class NetworkFailure(ProviderError):
    kind = "network"
    transient = True


class RequestTimeout(ProviderError):
    kind = "timeout"
    transient = True


class Cancelled(ProviderError):
    kind = "cancelled"


class BadRequest(ProviderError):
    kind = "bad_request"


def from_status(status: int) -> ProviderError:
    if status in (401, 403):
        return InvalidKey("Gemini rejected the API key (401/403). Open Settings and check your key.")
    if status == 404:
        return ModelUnavailable("That Gemini model is unavailable (404). Pick another model in Settings.")
    if status == 429:
        return RateLimited("Gemini rate limit reached (429). Your quota may be used up (free-tier limits are low). Wait a minute, or check your quota in Google AI Studio.")
    if status == 503:
        return Overloaded("Gemini is temporarily overloaded (503).")
    if status == 400:
        return BadRequest("Gemini could not process that request (400).")
    if 500 <= status < 600:
        return Overloaded(f"Gemini had a server problem ({status}).")
    return ProviderError(f"Gemini returned an unexpected error ({status}).")
