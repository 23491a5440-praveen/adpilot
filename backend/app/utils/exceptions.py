"""Application-level domain exceptions decoupled from HTTP transport."""


class ResourceNotFoundError(Exception):
    """Raised when a requested database entity does not exist."""


class DomainValidationError(Exception):
    """Raised when business or cross-field validation fails."""


class AuthenticationError(Exception):
    """Raised when authentication credentials or bearer tokens are invalid or expired."""


class ConflictError(Exception):
    """Raised when attempting to create a duplicate unique resource (e.g. email)."""


class BadRequestError(Exception):
    """Raised when a client supplies an invalid, expired, or unusable token/request."""


class RateLimitError(Exception):
    """Raised when a client exceeds rate limits for sensitive endpoints."""


class ServiceUnavailableError(Exception):
    """Raised when a required backend integration (e.g., SMTP) is unconfigured or unreachable."""
