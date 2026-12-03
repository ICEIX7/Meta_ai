from threading import Event
from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")

from app.voice import typhoon_mps


def test_already_cancelled_turn_never_encodes_audio():
    cancelled = Event()
    cancelled.set()
    with pytest.raises(InterruptedError):
        typhoon_mps.reply(None, [], cancelled=cancelled)


def test_speech_decoder_receives_causal_sdpa_mask():
    class Layer:
        def __call__(self, hidden, *, attention_mask, position_ids):
            assert attention_mask.shape == (1, 1, 3, 3)
            assert attention_mask[0, 0, 0, 1] < -1000
            assert attention_mask[0, 0, 2, 0] == 0
            assert attention_mask[0, 0, 1, 1] == 0
            return (hidden,)

    generator = SimpleNamespace(
        upsample=lambda reps: (reps[0][None], torch.ones(1, 3, dtype=torch.bool), torch.arange(3)[None]),
        input_proj=lambda value: value, layers=[Layer()], output_proj=lambda value: value,
        unit_vocab_size=4)
    assert typhoon_mps.predict_units(generator, torch.ones(3, 4)).shape == (1, 3)


def test_direct_generation_keeps_eos_hidden_state_and_restores_preprocessing(monkeypatch):
    calls = []

    def backbone(**kwargs):
        token = 5 if not calls else 128009
        calls.append(kwargs)
        logits = torch.zeros(1, 1, 128010)
        logits[0, 0, token] = 10
        return SimpleNamespace(logits=logits, hidden_states=[torch.ones(1, 1, 4)], past_key_values="cache")

    encode = lambda audio: audio
    preprocess = lambda source: source
    model = SimpleNamespace(
        encode_speech_only=encode,
        beats=SimpleNamespace(preprocess=preprocess),
        encode_speech_with_text=lambda conversation: (torch.ones(1, 2, 4), torch.ones(1, 2, dtype=torch.long)),
        llama_model=backbone, speech_generator=object(),
        llama_tokenizer=SimpleNamespace(decode=lambda tokens, **kwargs: "test answer"),
        ctc_pred_to_audio=lambda units: {"array": [0.1, 0.2], "sampling_rate": 16000})

    def units(generator, representations, **kwargs):
        assert representations.shape == (2, 4)
        return torch.ones(1, 2)

    monkeypatch.setattr(typhoon_mps, "predict_units", units)
    result = typhoon_mps.reply(model, [], progress=lambda *args, **kwargs: None)
    assert result["text"] == "test answer"
    assert model.encode_speech_only is encode
    assert model.beats.preprocess is preprocess
    assert len(calls) == 2
    assert calls[1]["past_key_values"] == "cache"
    monkeypatch.setattr(typhoon_mps, "predict_units", lambda *args, **kwargs: pytest.fail("Do not synthesize a tool proposal"))
    calls.clear()
    result = typhoon_mps.reply(model, [], speak_if=lambda text: False, progress=lambda *args, **kwargs: None)
    assert result["audio"] is None
    assert result["metrics"]["speech_decoding_ms"] == 0


def test_chunked_head_preserves_int4_row_quantization(monkeypatch):
    from optimum.quanto import qint4
    from optimum.quanto.nn import quantize_module
    from optimum.quanto.library.extensions.extension import get_extension
    from app.voice.quanto_mps import unpack_bits

    monkeypatch.setattr(get_extension("quanto_cpp"), "_lib", SimpleNamespace(unpack=unpack_bits))
    torch.manual_seed(17)
    weight = torch.randn(128, 256, dtype=torch.float16)
    linear = torch.nn.Linear(256, 128, bias=False, dtype=torch.float16)
    linear.weight = torch.nn.Parameter(weight, requires_grad=False)
    reference = quantize_module(linear, weights=qint4)
    reference.freeze()
    chunks = typhoon_mps.chunked_output_head(weight, block_rows=32, device="cpu")
    inputs = torch.randn(2, 256, dtype=torch.float16)
    with torch.no_grad():
        torch.testing.assert_close(chunks(inputs), reference(inputs), rtol=0, atol=0)


def test_fixed_narration_uses_full_assistant_template_states(monkeypatch):
    class Tokenizer:
        def apply_chat_template(self, conversation, **kwargs):
            assert conversation == [{"role": "assistant", "content": "พูดครบ"}]
            return "trained assistant template"
        def __call__(self, text, **kwargs):
            assert text == "trained assistant template"
            return {"input_ids": torch.tensor([[1, 2, 3, 4]])}
        def encode(self, text, **kwargs):
            return [9, 10]
        def decode(self, tokens, **kwargs):
            return "พูดครบ"
    def backbone(embeds, **kwargs):
        assert embeds.shape == (1, 4, 4)
        assert kwargs["speech_only"] is True and kwargs["forced_tokens"] == [9, 10]
        return {"tokens": [9, 10], "hidden": __import__("numpy").ones((4, 4), dtype="float16")}
    model = SimpleNamespace(
        encode_speech_only=lambda value: value,
        beats=SimpleNamespace(preprocess=lambda value: value),
        llama_tokenizer=Tokenizer(),
        llama_model=SimpleNamespace(model=SimpleNamespace(embed_tokens=torch.nn.Embedding(12, 4))),
        speech_generator=object(), ctc_pred_to_audio=lambda _: {"array": [0.1], "sampling_rate": 16000})
    def units(generator, representations, **kwargs):
        assert representations.shape == (4, 4)
        return torch.ones(1, 4)
    monkeypatch.setattr(typhoon_mps, "predict_units", units)
    assert typhoon_mps.reply(model, [], backbone=backbone, forced_text="พูดครบ")["text"] == "พูดครบ"
