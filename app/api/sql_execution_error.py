class SqlExecutionError(Exception):
    def __init__(self, message: str, *, retryable: bool, error_code: str):
        super().__init__(message)
        self.retryable = retryable
        self.error_code = error_code