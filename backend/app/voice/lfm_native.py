"""English-only native speech experiment for Apple Silicon; no tool access."""
import json
from pathlib import Path
import platform
import time
import wave


MODEL_ID = "mlx-community/LFM2.5-Audio-1.5B-4bit"
MODEL_REVISION = "55d4de65fa10fa935561aaaa995271d8b8ff2ee0"


def validate_lfm_snapshot(directory, language):
    if language != "en":
        raise ValueError("LFM2.5-Audio supports English speech only; Thai native mode is not available")
    folder = Path(directory).resolve(strict=True)
    required = ["config.json", "model.safetensors", "tokenizer.json",
                "audio_detokenizer/config.json", "audio_detokenizer/model.safetensors"]
    if not all((folder / name).is_file() for name in required):
        raise ValueError("Complete local LFM model and audio detokenizer are required")
    config = json.loads((folder / "config.json").read_text())
    if config.get("model_type") != "lfm_audio":
        raise ValueError("Not an LFM2 audio model snapshot")
    return folder


def load_local_lfm(directory, *, language):
    folder = validate_lfm_snapshot(directory, language)
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("This LFM experiment requires Apple Silicon macOS")
    import mlx.core as mx
    import numpy as np
    from mlx_audio.sts.models.lfm_audio import LFM2AudioModel, LFM2AudioProcessor, ChatState, LFMModality
    from mlx_audio.sts.models.lfm_audio.model import AUDIO_EOS_TOKEN

    mx.set_memory_limit(6 * 1024**3)
    mx.set_cache_limit(256 * 1024**2)
    model = LFM2AudioModel.from_pretrained(str(folder))
    processor = LFM2AudioProcessor.from_pretrained(str(folder))

    def generate(*, conversation, max_new_tokens=256):
        start = time.perf_counter()
        chat = ChatState(processor)
        for message in conversation:
            chat.new_turn(message["role"])
            content = message["content"]
            if isinstance(content, str):
                if message["role"] == "system":
                    content = "Respond with interleaved text and audio. Speak English. " + content
                chat.add_text(content)
            else:
                for item in content:
                    if item["type"] != "audio":
                        raise ValueError("Only local audio content is accepted")
                    with wave.open(item["audio_url"], "rb") as source:
                        if (source.getnchannels() != 1 or source.getsampwidth() != 2
                                or source.getframerate() != 16000 or not 0 < source.getnframes() <= 480000):
                            raise ValueError("Expected bounded mono PCM16 at 16 kHz")
                        samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
                    chat.add_audio(mx.array(samples), sample_rate=16000)
            chat.end_turn()
        chat.new_turn("assistant")
        text_tokens, audio_tokens = [], []
        first_audio_token_ms = None
        for token, modality in model.generate_interleaved(
            **dict(chat), max_new_tokens=min(max_new_tokens, 512),
            audio_temperature=1.0, audio_top_k=4,
        ):
            mx.eval(token)
            if modality == LFMModality.TEXT:
                text_tokens.append(token.reshape(-1))
            elif modality == LFMModality.AUDIO_OUT and token[0].item() != AUDIO_EOS_TOKEN:
                if first_audio_token_ms is None:
                    first_audio_token_ms = round((time.perf_counter() - start) * 1000)
                audio_tokens.append(token)
        if not audio_tokens or not text_tokens:
            raise ValueError("Model did not produce both text and speech")
        text = processor.tokenizer.decode(mx.concatenate(text_tokens).tolist(), skip_special_tokens=True)
        codes = mx.stack(audio_tokens, axis=1)[None, :]
        waveform = processor.decode_audio(codes, codec="detokenizer")
        mx.eval(waveform)
        samples = np.array(waveform).reshape(-1)
        return {"text": text, "audio": {"array": samples, "sampling_rate": 24000},
                "metrics": {"generation_ms": round((time.perf_counter() - start) * 1000),
                            "first_audio_token_ms": first_audio_token_ms,
                            "metal_peak_bytes": mx.get_peak_memory()}}
    return generate
