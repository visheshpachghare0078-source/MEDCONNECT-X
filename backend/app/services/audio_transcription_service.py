"""Optional speech-to-text integration for clinician-reviewed chat audio."""

from __future__ import annotations

from openai import AsyncOpenAI

from app.core.config import settings


async def transcribe_audio(*, content: bytes, filename: str, content_type: str) -> str:
    """Send explicitly selected audio to the configured transcription provider."""
    if not settings.audio_transcription_enabled or not settings.audio_transcription_api_key:
        raise RuntimeError("Audio transcription is not configured.")

    client = AsyncOpenAI(
        api_key=settings.audio_transcription_api_key,
        base_url=settings.audio_transcription_base_url or None,
        timeout=settings.audio_transcription_timeout_seconds,
    )
    result = await client.audio.transcriptions.create(
        model=settings.audio_transcription_model,
        file=(filename, content, content_type),
        response_format="json",
    )
    transcript = result.text.strip()
    if not transcript:
        raise ValueError("No speech was detected in the selected voice message.")
    if len(transcript) > 8000:
        raise ValueError("The transcript is too long to summarize. Use a shorter recording.")
    return transcript
