class ZteClientError(Exception):
    """Base class for router client errors."""


class DeviceUnreachableError(ZteClientError):
    """Raised when the router cannot be reached before a response arrives."""

    def __init__(
        self,
        message: str = "The router is unreachable. Check its address and your network connection.",
    ) -> None:
        super().__init__(message)


class LoginError(ZteClientError):
    """Raised when the router rejects the login attempt."""

    def __init__(
        self,
        message: str = "Authentication failed. Check the router username and password.",
    ) -> None:
        super().__init__(message)


class RequestFailedError(ZteClientError):
    """Raised when the router returns an unsuccessful HTTP response."""


class ScrapingError(ZteClientError):
    """Raised when a firmware-specific page cannot be parsed as expected."""

    def __init__(self, page_name: str, details: str) -> None:
        super().__init__(f"Could not parse the {page_name} page: {details}")
