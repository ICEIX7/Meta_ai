from pydantic import BaseModel


class PromptMessage(BaseModel):
    role: str
    content: str