"""Tiny ElevenLabs test. Uses about 60 characters of credit (once; the result is cached).

    python scripts/check_elevenlabs.py

Needs ELEVENLABS_API_KEY in .env. Prints the path to an mp3 if it worked.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rewire import voice  # noqa: E402

try:
    path = voice.synthesize("Rewire voice check. If you can hear this, the key works.")
    print(f"OK, saved {path}. Open it to listen.")
except Exception as e:
    print(f"FAILED: {e}")
    print("Check: is .env in the project folder? Does it have ELEVENLABS_API_KEY=... with no quotes or spaces?")
    sys.exit(1)
