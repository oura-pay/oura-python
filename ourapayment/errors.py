class OuraError(Exception):
    """Raised for every non-2xx API response and transport failure."""

    def __init__(self, code, message, status, details=None, request_id=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status  # HTTP status, or 0 for connection errors
        self.details = details
        self.request_id = request_id

    def __repr__(self):
        return f"OuraError(code={self.code!r}, status={self.status}, message={self.message!r})"
