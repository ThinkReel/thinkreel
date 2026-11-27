"""Per-project narration controls; provider capability validation belongs to the service."""
from pydantic import Field
from app.domain.values import Schema


class NarrationVoiceOptions(Schema):
    speed: float | None = Field(default=None, ge=0.5, le=2, allow_inf_nan=False)
    vol: float | None = Field(default=None, gt=0, le=10, allow_inf_nan=False)
    pitch: int | None = Field(default=None, ge=-12, le=12)
    instructions: str | None = Field(default=None, max_length=1000)
