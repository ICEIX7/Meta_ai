from pydantic import BaseModel


class PlannerPreviewRequest(BaseModel):
    command: str
