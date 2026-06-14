import whisper
import logging
import tempfile
import os

logger = logging.getLogger(__name__)

# Load Whisper model once at startup — not on every request
# whisper-base is fast and accurate enough for financial text
try:
    model = whisper.load_model("base")
    logger.info("Whisper base model loaded successfully")
except Exception as e:
    logger.error(f"Failed to load Whisper model: {e}")
    model = None


def transcribe_audio(audio_bytes: bytes) -> str:
    """
    Converts audio bytes (mp3/wav) to text using Whisper.
    Returns transcribed text string.
    """
    if model is None:
        logger.error("Whisper model not loaded")
        raise RuntimeError("Whisper model not available")

    # ── Write bytes to temp file ──────────────────────────────────────────────
    # Whisper needs a file path, not raw bytes
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False
        ) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        logger.info(f"Audio written to temp file: {tmp_path}")

        # ── Transcribe ────────────────────────────────────────────────────────
        result = model.transcribe(
            tmp_path,
            language="en",        # force English
            fp16=False,           # CPU safe — no GPU needed
            verbose=False
        )

        transcript = result.get("text", "").strip()

        if not transcript:
            logger.warning("Whisper returned empty transcript")
            raise ValueError("Could not transcribe audio — please try again or use text input")

        logger.info(f"Transcription successful: {transcript[:100]}...")
        return transcript

    except Exception as e:
        logger.error(f"Transcription failed: {e}", exc_info=True)
        raise

    finally:
        # ── Always clean up temp file ─────────────────────────────────────────
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
            logger.info("Temp audio file cleaned up")