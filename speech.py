"""Local speech I/O. Input and output audio are handled in memory by default."""

import os
import wave
from io import BytesIO
from pathlib import Path


class Speech:
    def __init__(self, assets):
        assets = Path(assets).resolve()
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ.setdefault("HF_HOME", str(assets / "hf"))
        os.environ.setdefault("OMP_NUM_THREADS", "3")
        from faster_whisper import WhisperModel
        from kokoro_onnx import Kokoro

        self.stt = WhisperModel(
            str(assets / "whisper"),
            device="cpu",
            cpu_threads=3,
            compute_type="int8",
            local_files_only=True,
        )
        self.tts = Kokoro(str(assets / "kokoro-v1.0.int8.onnx"), str(assets / "voices-v1.0.bin"))

    def speak(self, text, voice="af_heart", speed=1.0):
        import numpy as np

        if not text or len(text) > 280:
            raise ValueError("Expected a short reply")
        data, rate = self.tts.create(text, voice=voice, speed=speed, lang="en-us")
        signal = np.asarray(data, dtype=np.float32).flatten()
        if not signal.size or not np.isfinite(signal).all() or signal.max() < 0.01:
            raise ValueError("No usable audio")
        signal *= 0.87 / np.max(np.abs(signal))
        encoded = (signal * 32767).round().astype("<i2")
        buf = BytesIO()
        with wave.open(buf, "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", ""))
            f.writeframes(
                b"\0\0" * int(rate * 0.16) + encoded.tobytes() + b"\0\0" * int(rate * 0.23)
            )
        return buf.getvalue()

    def hear(self, wav):
        import numpy as np

        if len(wav) > 2_500_000:
            raise ValueError("Clip too large")
        with wave.open(BytesIO(wav), "rb") as f:
            if (
                f.getnchannels() != 1
                or f.getsampwidth() != 2
                or f.getframerate() not in (16000, 22050, 24000, 32000, 44100, 48000)
                or f.getnframes() / f.getframerate() > 20
            ):
                raise ValueError("Use up to 20 seconds of mono PCM16 WAV")
            data = (
                np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768
            )
            if not data.size or float(np.mean(data**2)) < 0.000006:
                return ""
            rate = f.getframerate()
        if rate != 16000:
            from soxr import resample

            data = resample(data, rate, 16000, quality="HQ").astype("float32")
        segments, _ = self.stt.transcribe(
            data, language="en", beam_size=5, condition_on_previous_text=False, temperature=0
        )
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.65).strip()
