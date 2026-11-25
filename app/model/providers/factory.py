# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from app.model.providers.image import GLMImageProvider, MiniMaxImageProvider, SeedreamProvider
from app.model.providers.video import MiniMaxVideoProvider, SeedanceProvider
from app.model.providers.text import TextProvider
from app.model.providers.speech import DashScopeSpeechProvider, MiniMaxSpeechProvider
from app.model.providers.wan import WanProvider

PROVIDERS = {"openai": TextProvider, "glm": GLMImageProvider, "minimax": MiniMaxSpeechProvider,
             "qwen-tts": DashScopeSpeechProvider, "cosyvoice": DashScopeSpeechProvider,
             "seedance": SeedanceProvider, "seedream": SeedreamProvider,
             "minimax-video": MiniMaxVideoProvider, "minimax-image": MiniMaxImageProvider, "wan": WanProvider}


def create_provider(spec):
    return PROVIDERS[spec.provider](spec)
