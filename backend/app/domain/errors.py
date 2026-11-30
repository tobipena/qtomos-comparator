class ValidationProblem(Exception):
    """Error legible para la persona y código estable para la interfaz."""

    def __init__(self, code: str, path: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.path, self.message, self.status = code, path, message, status

    def as_dict(self) -> dict:
        return {"code": self.code, "path": self.path, "message": self.message}


