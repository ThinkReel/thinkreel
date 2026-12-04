# Model capabilities and configuration

`config/studio.yaml`, or the configured SQL catalog, is the source of model choices. Settings loads and assembles it; `app/model/spec.py` validates specifications, `catalog.py` selects models and `providers/` converts protocols. `POST /api/models` exposes that same catalog without secrets. Restart after catalog changes.

## Model identity, selection and logging

The interface shows concrete versions, including complete dated identifiers. Public `version` is the display version; `model` is the actual request identifier. For Ark `ep-*` endpoints, `display_version` declares the bound version without replacing the endpoint ID in requests. Keep that declaration current when rebinding an endpoint. The direct DeepSeek `deepseek-flash` mapping was checked against its [official model table](https://api-docs.deepseek.com/quick_start/pricing) on 2026-11-21; requests still send `deepseek-flash`.

Identical model identifiers, addresses, credential-variable sources, capabilities, request parameters and prices are merged in dropdowns, preferring the recommended entry and retaining old IDs in `aliases`. Different channels or credentials are not merged merely because their display versions match.

Selection follows explicit `ModelOverrides`, compatible ratio/size/duration/audio/voice, real-mode credentials and positive price, usable `default_models`, then lowest configured unit price with catalog ID as tie-breaker. An invalid explicit choice fails rather than silently changing models. Automatic choice can fall back when a default is unavailable. Adding YAML for an unknown protocol does not implement a new adapter.

```yaml
default_models:
  text: deepseek
  image: seedream-5-flash
  video: minimax-h3
  speech: minimax-speech-hd
```

New conversations select available defaults. Saved explicit choices remain intact. Switching a model synchronizes conversation and current project preferences; unsupported resolution falls back to 720p when available, otherwise the first supported resolution. Story, ratio, duration and sound requirements are preserved. Unsubmitted requests are rebuilt; submitted jobs query the original model and completed clips are reused. Failed preference saving stops submission to prevent calling the old model.

Logs go to the startup console and `DATA_DIR/logs/app.log`, overridden by `LOG_FILE`. At INFO level, search for `模型` to find chat, subagent, summary and production calls. Real calls use one `call_id` across start, request, HTTP response and parsed return:

```text
模型开始 {"mode": "real", "operation": "text", "call_id": "…", "model": "…"}
模型HTTP返回 {"call_id": "…", "http_status": 200}
模型返回 {"call_id": "…", "elapsed_ms": 1530, "output_chars": 420, "usage": {"total_tokens": 860}}
```

These Chinese labels are actual runtime strings. HTTP return means a response arrived; parsed return means processing finished. Video submission records `task_id/submitted`, polling records state and download completion records asset readiness. Mock/cache labels distinguish simulated and reused results. Logs include model/version, latency, available usage and output counts, but exclude keys, prompt/reply bodies, media URLs and raw provider error bodies.

## Defaults and text-task profiles

Defaults were checked against official catalogs and prices on 2026-11-19:

| Capability | Catalog ID | Actual model | Estimate basis |
| --- | --- | --- | --- |
| Text | `deepseek` | `deepseek-v4-1-flash-261017` | Ark V4.1 Flash; conservative CNY 8/million tokens for input/output reservation |
| Image | `seedream-5-flash` | `doubao-seedream-5-0-flash-260915` | Multi-reference editing, 2K, CNY 0.12/image |
| Video | `minimax-h3` | `MiniMax-H3` | 768P, 4–15 seconds, first-frame/native audio; CNY 0.50/s at 768P, 0.80/s at 2K |

Text/images use `ARK_API_KEY`; default video uses `MINIMAX_API_KEY`. New projects default to H3-compatible 768P and ten-second shots; existing sessions retain their specifications. With only `DEEPSEEK_API_KEY`, automatic text selection falls back to `deepseek-direct`. The direct API requires `deepseek-flash`, currently mapped to DeepSeek-V4.1-Flash-1017, rather than Ark's dated identifier.

Ordinary chat uses disabled thinking and 8,192 output tokens. Script creation, whole-series planning and substantive revisions use local `script_thinking/script_max_tokens` overrides. Default DeepSeek entries enable reasoning with 393,216 tokens (384K), shared between reasoning and final output. Configure this only for a verified compatible endpoint. The specification permits up to 393,216, but the provider or gateway may support less.

Script review uses an independent ordinary-mode profile: initially 12,288 tokens, follow-up 8,192 and received invalid/truncated-response recovery 16,384. Many directions expand the allowance to `max(base, 4096 + directions × 320)`, within the model's configured cap. Storyboards use `storyboard_max_tokens`, default DeepSeek 32,768, with batches capped by allowance and at most eight shots. Other tasks retain their existing profiles.

```yaml
thinking: disabled
max_tokens: 8192
script_thinking: enabled
script_max_tokens: 393216
```

Task-local copies do not mutate shared chat settings or cross concurrent projects. Reasoning requests wait up to 600 seconds; ordinary production calls use 180 seconds. Timeouts are not automatically resubmitted. Only final content enters the work; reasoning text is not logged.

Caches include effective thinking mode, output allowance and model parameters. Resuming with only a changed output allowance can reuse a complete first draft with the same input/model/thinking. Unknown old POSTs still block resubmission. Received invalid text remains available for local recovery; a truncated first creation is not a valid script. Later review/revision truncation retains the latest complete draft.

`CreativeReview.issues[].category` accepts `editorial/timing/identity/execution/continuity`. Known values are trimmed and lowercased; unknown categories, bad severity or absent fixes remain errors. Expanded enums locally reparse saved invalid reviews and reuse complete old responses without resending unknown requests.

## Wan video models

Beijing-region list prices checked on 2026-11-23:

| Catalog ID | References | Duration | CNY/s 720p | CNY/s 1080p |
| --- | --- | --- | --- | --- |
| `wan-2.6-i2v-flash` | One first frame | 2–15 s | Silent 0.15 / audio 0.30 | Silent 0.25 / audio 0.50 |
| `wan-2.6-r2v-flash` | Up to five images | 2–10 s | Silent 0.15 / audio 0.30 | Silent 0.25 / audio 0.50 |
| `wan-2.7-r2v` | Up to five images | 2–15 s | 0.60 | 1.00 |

Flash requests set `parameters.audio=true` for native sound and explicitly false for postproduction narration or silence. A ten-second 720p Flash shot reserves CNY 3 with audio or 1.5 without; narration is additional. Wan 2.7 has no audio toggle or silent discount. Current export retains its native track even without a native-sound selection; use a Flash model with `audio=false` when complete silence is required. H3 remains the default video model.

Set Beijing `DASHSCOPE_API_KEY`; `WAN_BASE_URL` defaults to `https://dashscope.aliyuncs.com/api/v1` or can use a Beijing workspace endpoint. Other regions need matching keys and prices. Restart, refresh and select supported 720p/1080p settings. SQL catalogs require reimport.

```python
from app.config.settings import Settings
from app.domain import Brief
from app.model.providers.factory import create_provider

settings = Settings(mode="mock")
spec = settings.models["wan-2.6-r2v-flash"]
brief = Brief(title="Reunion", source="Two friends reunite",
              ratio="16:9", resolution="720p", shot_seconds=10,
              voiceover=False, native_audio=True)
body = create_provider(spec).build_video(
    "character1 waves to character2 under a shelter; fixed camera.",
    ["https://example.com/person1.png", "https://example.com/person2.png"], brief, 10)
assert body["parameters"]["size"] == "1280*720"
assert spec.price_for_resolution("720p", native_audio=False) == 0.15
```

This builds a request without a paid call. Approved references are ordered with principal characters first, bound to `characterN` for 2.6 or `图N` for 2.7, reserved and saved as `submitting`, submitted asynchronously, polled by saved ID and downloaded. Unknown states, including beyond the 24-hour query period, remain unverified rather than automatically paying again.

Image references and native sound are integrated. Reference videos, uploaded audio, voice cloning and combined first-frame references for 2.7 are not. Each R2V character image should contain one person. I2V follows first-frame ratio; R2V supplies project size/ratio.

Reference limits are shared by planning, saving, confirmation and prompt preparation. An explicit video selection always governs new requests. Only the default-selection path can adapt a multiperson shot to a compatible model with the same provider, address, credentials and no higher unit price, preserving ratio, duration, resolution and audio; for example Wan 2.6 I2V to equally priced R2V.

If no model fits, at most two filming repairs convert the shot to single-person reverses, action or props. Merely deleting references while retaining an impossible multiperson scene is forbidden. Submitted video and native lines/speakers remain protected. Actual adapted model and reason are saved in the shot/progress; project preference is unchanged.

```bash
.venv/bin/python -m scripts.verify_reference_capabilities
```

No input-video costs currently apply. Future video references must reserve their duration costs. 2.6 I2V and 2.7 disable provider prompt expansion; 2.6 R2V requests a single shot.

Official English protocol references: [I2V](https://help.aliyun.com/en/model-studio/image-to-video-api-reference), [2.6 R2V](https://help.aliyun.com/en/model-studio/legacy-wan-reference-to-video-api-reference), [2.7 R2V](https://help.aliyun.com/en/model-studio/wan-video-to-video-api-reference).

## Speech models and voices

The default is `minimax-speech-hd` / `speech-2.8-hd`, voice `Chinese (Mandarin)_Reliable_Executive`, using `MINIMAX_API_KEY`. List price checked on 2026-11-27 is CNY 3.5 per 10,000 billing characters, with each Chinese character counted twice. The conservative reservation is CNY 0.7 per 1,000 input-text characters: about 0.105 for 150 Chinese characters. This is configuration and pricing evidence, not a blind listening comparison.

| Catalog ID | Protocol / default voice | CNY/1,000 input-text characters | Prerequisite |
| --- | --- | --- | --- |
| `minimax-speech-hd` | MiniMax T2A / Reliable Executive | 0.7 | `MINIMAX_API_KEY` |
| `minimax-speech` | MiniMax T2A / youthful male | 0.4 | Same key; faster/lower-cost option |
| `qwen3-tts-flash` | Nonstreaming Bailian HTTP / Cherry | 0.08 | Beijing `DASHSCOPE_API_KEY`; at most 600 characters per segment |
| `cosyvoice-v3-flash` | SpeechSynthesizer HTTP / longanyang | 0.2 conservative | Beijing key and workspace-root `DASHSCOPE_COSYVOICE_BASE_URL` |

`MINIMAX_SPEECH_MODEL` overrides the older Turbo entry only; HD uses `MINIMAX_SPEECH_HD_MODEL`. Saved model/voice choices are not rewritten by default changes. Qwen produces 24 kHz mono WAV and accepts default speed/volume/pitch only; `speech_language` defaults to Auto. CosyVoice maps controls to rate/volume/pitch multiplier and supports `speech_instructions`. Explicit voice IDs must belong to the selected model.

MiniMax's official `POST /v1/get_voice` with `voice_type: all`, checked on 2026-11-27, returned 327 system voices. The catalog keeps 64 Chinese and 16 English voices, including Mandarin, Cantonese and legacy Chinese voices. Official `voice_name` values are display labels; requests retain complete original IDs, including spaces. Existing six entries stay first.

To change an existing film's independent narration, ask:

> Switch this project's narration to MiniMax HD's Reliable Executive male voice, preserve the video, words, background music and subtitles, then regenerate narration and compose.

The agent queries the catalog, calls `configure_narration_voice`, then submits `edit`. New speech costs apply, but video is reused. A default change alone does not perform that operation. New projects can set `model_overrides: {"speech":"minimax-speech-hd"}` and leave `voice_id` empty for the model default.

Audio settings, language and instructions enter the fingerprint. Bailian remote audio results are saved before download; download-only recovery does not resend TTS. Expired signed URLs require explicit handling.

```bash
# Read-only credential presence and line-cost inspection; no secret output or paid request.
.venv/bin/python -m scripts.inspect_audio_models
```

Compare actual listening on the same words, language and window for omissions, names, numbers, emotion and pauses. Changing TTS does not replace a video's native dialogue.

```mermaid
flowchart LR
  A["Speech model and voice"] --> B["Reservation and input fingerprint"]
  B --> C["MiniMax / Qwen / CosyVoice HTTP"]
  C --> D["Save local or remote result"]
  D --> E["Measure duration; at most 15% speed adjustment"]
  E --> F["Shared-source captions and episode mix"]
  E --> G["Local repair while other episodes continue"]
```

Official English references: [Qwen3-TTS Flash](https://help.aliyun.com/en/model-studio/qwen3-tts-flash), [CosyVoice v3 Flash](https://help.aliyun.com/en/model-studio/cosyvoice-v3-flash), [Qwen HTTP](https://help.aliyun.com/en/model-studio/qwen-tts-api), [CosyVoice HTTP](https://help.aliyun.com/en/model-studio/cosyvoice-tts-http-api).

## Catalog fields

| Field | Purpose and constraint |
| --- | --- |
| `base_url`, `key_env` | Provider address and secret environment-variable **name**, never the secret value |
| `model`, `model_env` | Request model identifier; nonempty environment override supports `ep-*` |
| `display_version` | Declared endpoint version for display/logging; does not change request ID |
| `kind`, `provider` | Capability and implemented protocol adapter |
| `required_env` | Required non-key connection variables |
| `unit_price` | Reservation price; zero means unpriced and blocks real calls |
| `billing` | Usage rates bound to host/version, snapshotted before submission |
| `unit_prices_by_resolution`, `silent_unit_prices_by_resolution` | Video CNY/s by resolution, with silent rate only when native audio is disabled |
| `aspect_ratios`, `durations`, `resolutions` | Actual supported image/video specifications |
| `image_size`, `sizes_by_ratio`, `size_profiles` | Fixed/default or named image size mappings |
| `max_reference_images`, `reference_mode` | Real supplier reference limit; video `first_frame/reference_images` |
| `native_audio` | Video sound support; project `NativeAudio` and `Voiceover` cannot both be true |
| `voice_id`, `voice_ids`, `voice_names` | Default, selectable IDs and display names; default must belong to a nonempty list |
| `voice_setting`, `audio_setting` | Speed/volume/pitch; sample rate, bitrate, mp3/wav/flac and one/two channels |
| `max_speech_chars` | Single speech-request limit |
| `max_tokens`, `max_prompt_chars`, `temperature`, `thinking` | Text limits, sampling and optional enabled/disabled thinking protocol |
| `script_thinking`, `script_max_tokens` | Script-only override; output allowance 1,024–393,216 |
| `storyboard_max_tokens` | Storyboard creation/structure allowance 1,024–393,216 |
| `supports_vision` | Explicit verified `image_url` support; false by default |

Image size priority is request `ImageSize` profile, default profile, fixed size, then ratio mapping. GLM fixed size takes priority over ratio mappings. Missing mappings fail before paid calls. Legacy Seedream `image_size: 2K` has compatibility mappings; new catalogs should declare them.

## Reservations and usage settlement

The ledger reserves before submission and appends settlement after returned usage. **Settled** and **pending estimates** are distinct; their sum is current expected commitment. Settlement does not rewrite the original reservation. Polling, cache reuse and download retry add no generation charge.

Production estimates are not spending ceilings; full calculated usage remains recorded even above the estimate. Remaking a clip or episode creates a new video version, reuses valid speech and records only new costs; the original project remains intact.

| Model | Returned usage and rates, CNY, checked 2026-11-27 |
| --- | --- |
| Ark DeepSeek V4.1 Flash | `prompt_tokens`: 2/million, cache hit 0.04/million; `completion_tokens`: 8/million; off-peak multiplier 0.5 |
| Seedance 2.0 Fast | `usage.completion_tokens`: 37/million at 480p/720p |
| Seedance 2.0 standard | 46/million at 480p/720p, 51 at 1080p, 26 at 4k |
| MiniMax Turbo / HD | `extra_info.usage_characters`: 0.2 / 0.35 per 1,000 billing characters; not `word_count` |
| Qwen3 TTS / CosyVoice v3 Flash | `usage.characters`: 0.08 / 0.1 per 1,000 billing characters |

Seedance rates assume image inputs, not input video. Supplier-confirmed uncharged failures release reservations; unknown POSTs, absent usage and historical requests without price snapshots retain estimates. Other models without usage rates retain configured estimates. Direct DeepSeek dollar prices are not replaced with Ark CNY prices without an explicit conversion rate.

`billing.host/model_version` must match the actual configuration. Endpoint rebinding requires updating both `display_version` and billing version. Ark peak windows use submission time: weekdays UTC 01–04 and 06–10; holidays are not detected. Account discounts and cross-window billing may differ. Provider invoices are authoritative.

```mermaid
flowchart LR
  A["Check pricing"] --> B["Save reservation and rate snapshot"]
  B --> C["Provider generation"]
  C --> D["Save returned usage"]
  D --> E["Append settlement and release difference"]
  E --> F["Download and production"]
  C --> G["Unknown: retain reservation"]
```

Script output limits are already token counts and are not multiplied by character-to-token factors. Reasoning tokens already included in `completion_tokens` are not counted twice.

```bash
.venv/bin/python -m scripts.verify_budget_settlement
.venv/bin/python -m scripts.verify_script_reasoning
```

## Addresses, environment overrides and sample configuration

Each entry directly contains address, credential variable and model identifier. `${NAME:-default}` placeholders work for model, address and credential-variable name. Without a placeholder, nonempty `model_env`, or the default uppercase catalog-ID `_MODEL` variable, overrides the plain model string. Empty overrides preserve YAML defaults. `key_env` must resolve to a variable name, not its value.

```bash
# Keep the catalog ID "deepseek" while using the official direct endpoint.
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_KEY_ENV=DEEPSEEK_API_KEY
DEEPSEEK_MODEL=deepseek-flash
# Configure DEEPSEEK_API_KEY separately.
SEEDANCE_FAST_MODEL=ep-your-endpoint-id
```

Older `endpoints` configuration should move `base_url/key_env` into models, remove `endpoint_id/endpoint_id_env` and move old `*_ENDPOINT_ID` values into `*_MODEL`. SQL import writes the retained legacy `endpoints` column as `{}`; the application no longer reads it.

```yaml
models:
  seedream-4:
    base_url: https://ark.cn-beijing.volces.com/api/v3
    key_env: ARK_API_KEY
    kind: image
    provider: seedream
    model: doubao-seedream-4-0-250828
    unit_price: 0  # Unpriced: set your account's actual price before real calls.
    aspect_ratios: ["9:16", "16:9", "1:1"]
    image_size: 2K
    max_reference_images: 4
    size_profiles:
      2K:
        "9:16": "1536x2732"
        "16:9": "2732x1536"
        "1:1": "2048x2048"
```

```bash
curl -sS http://127.0.0.1:8000/api/models \
  -H 'Content-Type: application/json' -d '{}'
curl -sS http://127.0.0.1:8000/api/projects \
  -H 'Content-Type: application/json' \
  -d '{"Title":"Ratio example","Source":"A clockmaker lights a lamp on a rainy night.","ContentLanguage":"en","Episodes":1,"EpisodeSeconds":20,"ShotSeconds":5,"Ratio":"16:9","Resolution":"720p","ImageSize":"2K","Voiceover":false,"ModelOverrides":{"image":"seedream-4","video":"seedance-fast"}}'
```

Run the sample in mock mode; add Bearer headers when `API_TOKEN` is enabled. Configured dimensions and durations still need verification against the real account. Text-only chat does not require production models until project creation. Silent projects do not submit speech requests.

## Seedance portrait provenance and vision boundaries

Photographic realism and trusted portrait provenance are separate. Reference repair preserves a realistic project's photographic style rather than forcing illustration.

Seedance 2.0 can accept same-account original text-to-image outputs from Seedream 5.0 pro/flash within the preceding 30 days, or provider-preconfigured/authorized portrait assets. Image-to-image results, cross-account images, edited files and expired outputs are not automatically trusted. The repository's Flash entry is `seedream-5-flash`, override `SEEDREAM_5_FLASH_MODEL`, key `ARK_API_KEY`, declared version `doubao-seedream-5-0-flash-260915`.

Generation saves true version, time, original text-to-image status, source URL and content checksum. Eligible original files use the original URL; an expiring signed URL can be replaced by verified archival access without reencoding. Missing historical evidence is not fabricated. A usable `asset://asset-…` may be supplied through shot handling. Valid provenance does not guarantee supplier moderation acceptance.

Vision input must be explicitly verified and configured. Unconfigured, mock or uncertain review stays `visual_review=pending`; frame sampling is not complete film viewing. See [delivery quality](quality-delivery.en.md).

Pricing sources: [DeepSeek](https://api-docs.deepseek.com/quick_start/pricing), [Ark pricing](https://ark.volcengine.com/region:cn-beijing/docs/model-pricing), [MiniMax pricing](https://platform.minimaxi.com/docs/guides/pricing-paygo). Ark and some regional provider references may be available only in Chinese. Catalog inspection and offline verification are not paid quality comparisons.
