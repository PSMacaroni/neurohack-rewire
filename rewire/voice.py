"""Unit 10d: ElevenLabs spoken treatment briefing (Best Use of ElevenLabs prize).

Contract:
    briefing_text(patient_id, year, plan, region_names, percent_restored, recall_before, recall_after,
                  audience="clinician"|"patient") -> str          template only, no LLM (accurate + disclosable)
    synthesize(text, voice_id=None) -> Path to mp3                   cached by hash of (text, voice, model)

Key: put ELEVENLABS_API_KEY in .env (never commit it). Run scripts/check_elevenlabs.py once to test.
SDK note: written for the `elevenlabs` Python SDK v1+ (client.text_to_speech.convert). If the call
signature changed, check https://elevenlabs.io/docs and fix only this file.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv

from . import config
from .types import Plan

load_dotenv(config.ROOT / ".env")


def briefing_text(patient_id: int, year: float, plan: Plan, region_names: list[str] | None,
                  percent_restored: float, recall_before: float, recall_after: float,
                  audience: str = "clinician") -> str:
    plan_txt = plan.to_text(region_names)
    if audience == "patient":
        return (f"Here is what the model suggests for this simulated patient. {plan_txt} "
                f"In the simulation, this brought brain rhythms about {percent_restored:.0f} percent of the way "
                f"back to healthy, and memory recall improved from {recall_before:.0%} to {recall_after:.0%}. "
                f"This is a research idea tested only in a computer model, not medical advice.")
    return (f"Simulated patient {patient_id}, disease year {year:.0f}. Recommended plan: {plan_txt} "
            f"Simulated outcome: {percent_restored:.0f} percent of the healthy rhythm pattern restored; "
            f"recall overlap from {recall_before:.2f} to {recall_after:.2f}. "
            f"Model-generated hypothesis; doses are in model units, not milliamps.")


def synthesize(text: str, voice_id: str | None = None, model_id: str = config.ELEVEN_MODEL_ID) -> Path:
    voice_id = voice_id or os.getenv("ELEVENLABS_VOICE_ID") or config.ELEVEN_DEFAULT_VOICE_ID
    key = hashlib.sha1(f"{voice_id}|{model_id}|{text}".encode()).hexdigest()[:16]
    out = config.AUDIO_DIR / f"{key}.mp3"
    if out.exists():
        return out                                    # cached: costs no credits
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY missing: copy .env.example to .env and paste your key")
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=api_key)
    audio = client.text_to_speech.convert(voice_id=voice_id, model_id=model_id, text=text,
                                          output_format="mp3_44100_128")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        if isinstance(audio, (bytes, bytearray)):
            f.write(audio)
        else:
            for chunk in audio:
                f.write(chunk)
    return out
