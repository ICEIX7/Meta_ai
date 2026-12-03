"""Offline, bounded Typhoon2 audio research loader for Apple Silicon.

Not enabled in the desktop app. The caller owns process lifetime, audio consent,
and the explicit approval to execute the hash-pinned generated model sources.
"""
import gc
import hashlib
import importlib
import json
from pathlib import Path
import sys
import time

from app.voice.typhoon_port_sources import prepare_sources


WEIGHT_SHARDS = {
    "pytorch_model-00001-of-00004.bin": (4884845301, "18a5ab4024b1f86f96f88917e374fa65a20faed26604387f537e5cef8fd02a72"),
    "pytorch_model-00002-of-00004.bin": (4915939914, "791f35f49a17984139a624e681d6034265b9f0af6e703e24fda5b61c72ffbf85"),
    "pytorch_model-00003-of-00004.bin": (4915939978, "fb1b59f02df617d2da6d37ec18556fdc758b7d4851c1e160ee5ba3035f376c21"),
    "pytorch_model-00004-of-00004.bin": (4647114854, "7ec6b6fb06af427ed91f3cdc51c9228bf0e13eeb0d98c88f4a397a15ef841170"),
}


def validate_shard(root, name, *, verify_hash=False):
    root = Path(root).resolve(strict=True)
    if name not in WEIGHT_SHARDS:
        raise ValueError("Unknown checkpoint shard")
    path = (root / name).resolve(strict=True)
    size, expected_hash = WEIGHT_SHARDS[name]
    if path.parent != root or path.stat().st_size != size:
        raise ValueError("Checkpoint shard is outside snapshot or incomplete")
    if verify_hash:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while block := stream.read(8 * 1024**2):
                digest.update(block)
        if digest.hexdigest() != expected_hash:
            raise ValueError("Checkpoint shard hash mismatch")
    return path


def checked_json(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Configuration hash mismatch: {Path(path).name}")
    return json.loads(data)


def chunked_output_head(weight, *, block_rows=4096, device="mps"):
    """Keep the vocabulary projection's dequantization workspace bounded.

    Row-aligned groups preserve the same int4 quantization as the full matrix.
    Quanto's generic MPS fallback otherwise expands the entire vocabulary at
    once, requiring several additional GB for a single output token.
    """
    import torch
    from optimum.quanto import qint4
    from optimum.quanto.nn import quantize_module

    if weight.ndim != 2 or not 1 <= block_rows <= 4096:
        raise ValueError("Invalid output-head chunk size")

    class OutputHead(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.chunks = torch.nn.ModuleList()
            for start in range(0, weight.shape[0], block_rows):
                part = weight[start:start + block_rows].to(dtype=torch.float16, device="cpu")
                linear = torch.nn.Linear(part.shape[1], part.shape[0], bias=False,
                                         device="meta", dtype=part.dtype)
                linear.weight = torch.nn.Parameter(part, requires_grad=False)
                quantized = quantize_module(linear, weights=qint4)
                quantized.freeze()
                self.chunks.append(quantized.to(device))

        def forward(self, hidden):
            return torch.cat([chunk(hidden) for chunk in self.chunks], dim=-1)

    return OutputHead()


def build_empty(snapshot, tokenizer, fairseq, generated):
    """Construct parameters on meta; do not allocate the original 19-GB model."""
    import torch
    from accelerate import init_empty_weights

    root = prepare_sources(snapshot, fairseq, generated)
    if root.name != "niva_typhoon_port":
        raise ValueError("Generated package must be named niva_typhoon_port")
    sys.path.insert(0, str(root.parent))
    try:
        config_module = importlib.import_module("niva_typhoon_port.configuration_typhoon2audio")
        module = importlib.import_module("niva_typhoon_port.modeling_typhoon2audio")
    finally:
        sys.path.pop(0)
    data = checked_json(Path(snapshot) / "config.json", "829abf930450dace71e4c8447ef4f0080dd626bc33c1b01dc3297621a0c902ff")
    checked_json(Path(tokenizer) / "config.json", "810ec102655cae83c4d09263b8437b8961d33905d1ffaed8f180b64da5aa88d7")
    config = config_module.Typhoon2AudioConfig(**data)
    config.llama_base_model = str(Path(tokenizer).resolve(strict=True))
    old_dtype = torch.get_default_dtype()
    original_initializer = module.init_bert_params
    try:
        # All learned tensors must come from the checkpoint. The upstream BEATs
        # initializer copies through CPU, which is invalid for meta parameters.
        module.init_bert_params = lambda _: None
        torch.set_default_dtype(torch.float16)
        with init_empty_weights(include_buffers=False):
            model = module.Typhoon2Audio2AudioForConditionalGeneration(config)
    finally:
        module.init_bert_params = original_initializer
        torch.set_default_dtype(old_dtype)
    return model


def load_weights(model, snapshot, progress=print, *, audio_only=False, device="mps"):
    import torch
    from accelerate.utils import set_module_tensor_to_device
    from optimum.quanto import quantize, qint4
    from optimum.quanto.nn import QLinear

    if device not in {"cpu", "mps"} or (device == "cpu" and not audio_only):
        raise ValueError("Unsupported native audio device")

    root = Path(snapshot).resolve(strict=True)
    index = checked_json(root / "pytorch_model.bin.index.json", "0d52a573083b283b19b7ae150329cb00bcf16eb80c4fbd62972cfa6611b8dbe4")
    weights = index["weight_map"]
    if set(weights.values()) != set(WEIGHT_SHARDS):
        raise ValueError("Checkpoint inventory does not match pinned release")
    for name in WEIGHT_SHARDS:
        validate_shard(root, name)
    if audio_only:
        model.llama_model.model.layers = torch.nn.ModuleList()
        model.llama_model.model.norm = torch.nn.Identity()
        model.llama_model.lm_head = torch.nn.Identity()
    else:
        quantize(model, weights=qint4, include=["llama_model.*"])
    expected = set(dict(model.named_parameters(remove_duplicate=False)))
    buffers = dict(model.named_buffers(remove_duplicate=False))
    loaded = set()
    for shard in sorted(set(weights.values())):
        progress(f"Verifying and loading {shard}", flush=True)
        path = validate_shard(root, shard, verify_hash=True)
        state = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
        for name in sorted(name for name, owner in weights.items() if owner == shard):
            if audio_only and name.startswith("llama_model.") and name != "llama_model.model.embed_tokens.weight":
                continue
            if name not in expected and name not in buffers:
                raise ValueError(f"Unexpected checkpoint tensor: {name}")
            tensor = state[name]
            if not isinstance(tensor, torch.Tensor):
                raise ValueError("Checkpoint value is not a tensor")
            module_path, _, field = name.rpartition(".")
            owner = model.get_submodule(module_path) if module_path else model
            if getattr(owner, field).shape != tensor.shape:
                raise ValueError(f"Checkpoint tensor shape mismatch: {name}")
            dtype = torch.float32 if name.startswith("vocoder.") else torch.float16
            if name == "llama_model.lm_head.weight":
                model.llama_model.lm_head = chunked_output_head(tensor)
            elif isinstance(owner, QLinear) and field == "weight":
                set_module_tensor_to_device(model, name, "cpu", value=tensor, dtype=dtype)
                owner.freeze()
                # QLinear scale buffers are not part of the source checkpoint.
                owner.input_scale = torch.ones((), dtype=dtype)
                owner.output_scale = torch.ones((), dtype=dtype)
                owner.to("mps")
            else:
                set_module_tensor_to_device(model, name, device, value=tensor, dtype=dtype)
            loaded.add(name)
            del tensor
        del state
        gc.collect()
        torch.mps.empty_cache()
        progress(f"Loaded {len(loaded)} tensors; MPS {torch.mps.current_allocated_memory() / 1024**3:.2f} GiB", flush=True)
    if expected - loaded:
        raise ValueError(f"Missing checkpoint parameters: {sorted(expected - loaded)[:10]}")
    for name, value in model.named_buffers():
        if value.is_meta:
            raise ValueError(f"Uninitialized model buffer: {name}")
    # Non-persistent rotary buffers are initialized by construction, not weights.
    model.to(device)
    model.eval()
    return model


def predict_units(generator, representations, *, cancelled=None):
    """Preserve causal attention when replacing CUDA-only FlashAttention by SDPA."""
    import torch


    hidden, valid, positions = generator.upsample([representations])
    hidden = generator.input_proj(hidden)
    length = hidden.shape[1]
    if length > 2000:
        raise ValueError("Speech unit sequence exceeds experiment memory budget")
    mask = torch.full((1, 1, length, length), torch.finfo(hidden.dtype).min,
                      device=hidden.device, dtype=hidden.dtype).triu(1)
    mask = mask.masked_fill(~valid[:, None, None, :], torch.finfo(hidden.dtype).min)
    for layer in generator.layers:
        if cancelled is not None and cancelled.is_set():
            raise InterruptedError("Native audio turn interrupted")
        hidden = layer(hidden, attention_mask=mask, position_ids=positions)[0]
    return generator.output_proj(hidden).float().argmax(-1).masked_fill(~valid, generator.unit_vocab_size)


def reply(model, conversation, *, max_new_tokens=64, cancelled=None, progress=print, backbone=None, audio_cache=None, speak_if=None, forced_text=None):
    """Direct audio embeddings -> autoregressive hidden states -> learned speech units."""
    import torch

    if not 1 <= max_new_tokens <= 80:
        raise ValueError("Token budget must be between 1 and 80")
    if cancelled is not None and cancelled.is_set():
        raise InterruptedError("Native audio turn interrupted")
    started = time.monotonic()
    tokens, hidden = [], []
    backbone_metrics = {}
    # Quanto tensor subclasses require version counters on PyTorch 2.11.
    # no_grad still disables gradient recording without inference-tensor views.
    with torch.no_grad():
        # SoundFile defaults to float64, which MPS cannot store. This changes
        # the sample representation, never transcribes or rewrites speech.
        import numpy as np
        original_encode = model.encode_speech_only
        original_preprocess = model.beats.preprocess
        def encode_audio(audio):
            samples = np.asarray(audio, dtype=np.float32)
            key = (id(model), hashlib.sha256(samples.tobytes()).hexdigest())
            if audio_cache is not None and key in audio_cache:
                return audio_cache[key]
            encoded = original_encode(samples)
            if audio_cache is not None:
                audio_cache[key] = encoded.detach()
                while len(audio_cache) > 8:
                    audio_cache.pop(next(iter(audio_cache)))
            return encoded
        try:
            model.encode_speech_only = encode_audio
            # Kaldi's signal-processing operators are kept on CPU. Learned
            # audio encoders still receive their features directly on MPS.
            model.beats.preprocess = lambda source, *args, **kwargs: original_preprocess(
                source.cpu(), *args, **kwargs).to(source.device)
            if forced_text is None:
                embeds, mask = model.encode_speech_with_text(conversation)
            else:
                # Match upstream synthesize_speech's training template exactly.
                template = model.llama_tokenizer.apply_chat_template(
                    [{"role": "assistant", "content": forced_text}], tokenize=False)
                ids = model.llama_tokenizer(template, return_tensors="pt")["input_ids"]
                device = model.llama_model.model.embed_tokens.weight.device
                ids = ids.to(device)
                embeds = model.llama_model.model.embed_tokens(ids)
                mask = torch.ones_like(ids)
        finally:
            model.encode_speech_only = original_encode
            model.beats.preprocess = original_preprocess
        encoded_at = time.monotonic()
        if embeds.shape[1] > 4096:
            raise ValueError("Audio conversation exceeds experiment context budget")
        if backbone is not None:
            forced_tokens = None
            if forced_text is not None:
                forced_tokens = model.llama_tokenizer.encode(forced_text, add_special_tokens=False)
                if not 1 <= len(forced_tokens) <= max_new_tokens:
                    raise ValueError("Speech content exceeds token budget")
            outcome = backbone(embeds.detach().cpu().numpy().astype(np.float16),
                               max_tokens=max_new_tokens, cancelled=cancelled,
                               **({"forced_tokens": forced_tokens, "speech_only": True} if forced_tokens is not None else {}))
            tokens = outcome["tokens"]
            representations = torch.from_numpy(outcome["hidden"]).to(device=embeds.device, dtype=embeds.dtype)
            backbone_metrics = outcome.get("metrics", {})
        else:
            if forced_text is not None:
                raise ValueError("Forced speech requires the verified backbone")
            inputs = {"inputs_embeds": embeds}
            past = None
            for step in range(max_new_tokens):
                if cancelled is not None and cancelled.is_set():
                    raise InterruptedError("Native audio turn interrupted")
                result = model.llama_model(**inputs, attention_mask=mask, past_key_values=past,
                                           use_cache=True, output_hidden_states=True, return_dict=True,
                                           num_logits_to_keep=1)
                token = result.logits[:, -1].argmax(-1)
                number = token.item()
                hidden.append(result.hidden_states[-1][:, -1:, :])
                if number in {128001, 128008, 128009}:
                    break
                tokens.append(number)
                past = result.past_key_values
                inputs = {"input_ids": token[:, None]}
                mask = torch.cat([mask, torch.ones_like(mask[:, :1])], dim=1)
                if step % 8 == 0:
                    progress(f"Decoded {step + 1} tokens", flush=True)
            representations = torch.cat(hidden, dim=1).squeeze(0)
        if not tokens:
            raise ValueError("Model produced no speech content")
        text = model.llama_tokenizer.decode(tokens, skip_special_tokens=True)
        if forced_text is not None and text != forced_text:
            raise ValueError("Speech decoder text mismatch")
        decoded_at = time.monotonic()
        if speak_if is not None and not speak_if(text):
            return {"text": text, "audio": None, "metrics": {**backbone_metrics,
                    "generation_ms": (time.monotonic() - started) * 1000,
                    "audio_encoding_ms": (encoded_at - started) * 1000,
                    "text_decoding_ms": (decoded_at - encoded_at) * 1000,
                    "speech_decoding_ms": 0}}
        units = predict_units(model.speech_generator, representations, cancelled=cancelled)
        if cancelled is not None and cancelled.is_set():
            raise InterruptedError("Native audio turn interrupted")
        audio = model.ctc_pred_to_audio(units)
    return {"text": text, "audio": audio,
            "metrics": {**backbone_metrics, "generation_ms": (time.monotonic() - started) * 1000,
                        "audio_encoding_ms": (encoded_at - started) * 1000,
                        "text_decoding_ms": (decoded_at - encoded_at) * 1000,
                        "speech_decoding_ms": (time.monotonic() - decoded_at) * 1000}}
