"""Application-level domain exceptions decoupled from HTTP transport."""


class ResourceNotFoundError(Exception):
    """Raised when a requested database entity does not exist."""


class DomainValidationError(Exception):
    """Raised when business or cross-field validation fails."""
