from pydantic import BaseModel


class ErrorSchema(BaseModel):
    """Define how an error message is represented."""
    message: str