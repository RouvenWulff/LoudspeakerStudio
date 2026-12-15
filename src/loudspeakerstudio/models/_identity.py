"""Shared identity checks for domain objects and references."""

from uuid import UUID


def validate_id(name: str, value: UUID) -> None:
    """Require a non-nil UUID without assigning or changing an identity."""
    if not isinstance(value, UUID):
        raise TypeError(f"{name} must be a UUID")
    if value.int == 0:
        raise ValueError(f"{name} must not be the nil UUID")
