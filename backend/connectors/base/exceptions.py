"""Connector error hierarchy. `retryable` drives the worker's retry policy."""


class ConnectorError(Exception):
    retryable: bool = False

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class ConnectorUnavailable(ConnectorError):
    """The marketplace or network is temporarily unreachable."""

    retryable = True


class ConnectorTimeout(ConnectorError):
    retryable = True


class RateLimited(ConnectorError):
    retryable = True

    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: float | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message, details=details)
        self.retry_after_seconds = retry_after_seconds


class ParseError(ConnectorError):
    """The source responded but its content could not be parsed."""


class ConfigurationError(ConnectorError):
    """The connector is misconfigured; retrying will not help."""


class Blocked(ConnectorError):
    """The marketplace refused access (anti-bot challenge, CAPTCHA, access denied).

    Not retried within the scan: retrying quickly makes blocks worse. The connector's health
    is set to `down` with reason `blocked`. MP Scanner never tries to bypass such checks.
    """


class SessionRequired(ConnectorError):
    """The connector needs a valid logged-in session (missing, expired or rejected)."""


class ConnectorNotFound(ConnectorError):
    pass
