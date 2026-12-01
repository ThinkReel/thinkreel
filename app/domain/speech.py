"""Per-project narration controls; provider capability validation belongs to the service."""
from pydantic import Field
from app.domain.values import Schema


class NarrationVoiceOptions(Schema):
    speed: float | None = Field(default=None, ge=0.5, le=2, allow_inf_nan=False)
    vol: float | None = Field(default=None, gt=0, le=10, allow_inf_nan=False)
    pitch: int | None = Field(default=None, ge=-12, le=12)
    instructions: str | None = Field(default=None, max_length=1000)


class ShotVoiceConfig(NarrationVoiceOptions):
    """Explicit per-shot selection, persisted with the storyboard."""
    model_code: str | None = Field(default=None, min_length=1, max_length=100)
    voice_id: str | None = Field(default=None, min_length=1, max_length=100)
