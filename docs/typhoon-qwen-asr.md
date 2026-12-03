# Local Typhoon + Qwen ASR

Desktop startup enables the pair from backend/local-dual-asr.json when all local
paths exist. Direct backend runs require LOCAL_ASR_PAIR_ENABLED=true. Missing
assets retain the existing local Qwen 0.6B path; no cloud fallback is added.

Current route (2026-10-22): VAD/overlap -> Qwen ASR 1.7B MLX with automatic
language detection -> optional Typhoon CPU review of the SAME PCM -> text
LLM/tools -> local TTS. Qwen owns the transcript, including English names,
mixed Thai/English and numeric spelling. The Thai-focused model is not a
cross-language veto: English/mixed-script and digit-only results use one
multilingual recognizer, not a false two-model agreement claim.

Thai-only commands and numeric words (including zero through nine) trigger
Typhoon review. Differing Thai action words/numbers or unavailable required
review require repetition. Comparison tolerates whitespace, final sentence
punctuation, casing and Thai/Arabic digit glyphs only. It does not equate 15
and 50, remove leading zeroes, rewrite decimals or infer a proper name.
Inference is sequential, not parallel. Manifest keys `primary_*` still locate
Typhoon and `review_*` still locate Qwen for compatibility with existing
machine-local installs; they no longer describe inference order.

These are conservative rules, not calibrated confidence. Single-model English
transcription can still be wrong. No LLM invents transcript corrections.
Agreement is not proof of accuracy, and the raw-transcript preference cannot
bypass required review. Empty/unsupported/repetitive local results do not
become automatically accepted commands. Qwen's output budget is 512 tokens,
not 256, reducing truncation of longer utterances without changing the audio
duration limit. No forced Thai language or hotword-filled prompt is used.

This release processes completed utterances, NOT live partial-token streaming.

## Reproducibility

- Isolated backend/.venv-typhoon-asr, Python 3.12; NeMo 2.4.0,
  Torch/Torchaudio 2.8.0, Transformers 4.52.0, PyArrow 21.0.0,
  Pandas 2.3.3, PEFT 0.15.2, NumPy 1.26.4.
- Primary: typhoon-ai/typhoon-asr-realtime revision
  2c58a30ba9a3bf92d095a5df91bec6996f04c3a1, CC BY 4.0.
- Review: mlx-community/Qwen3-ASR-1.7B-8bit revision
  a8379a2e2f9e313c9292cdf1af4055ab56d50d55, Apache 2.0.
- Workers inherit no provider keys and use HF offline flags. Primary idles out
  after five minutes; reviewer after one. Each stage has the existing 20-second
  local runtime limit. Cancellation cleans private temporary audio.
- Environments/weights remain machine-local, not portable app contents.

## Previous Route M5 Smoke Test, 2026-10-21

Synthetic fixtures, not owner microphone recordings:
- Primary restore 2.02s; short wake inference 0.20s.
- Cold worker wake turn 6.00s, text 'นี่ว่า'.
- Next command including Qwen review cold load 2.25s. Both returned
  'นี่ว่าเปิดแอปเครื่องคิดเลขให้หน่อย'. No tool executed.
- Full ASRService replay including VAD/overlap: cold wake 5.75s; next reviewed
  command 1.72s; a one-second silent WAV was discarded. Both speech cases were
  accepted. All trial processes were closed afterward.

These two cases do not certify general accuracy, peak RAM, overlap rejection or
live latency. Owner-labelled Thai/English/numeric/silence tests are still needed.

Sources:
https://huggingface.co/typhoon-ai/typhoon-asr-realtime
https://github.com/scb-10x/typhoon-asr
https://huggingface.co/mlx-community/Qwen3-ASR-1.7B-8bit

## Multilingual Route Check, 2026-10-22

Temporary macOS-generated speech fixtures, not owner microphone recordings.
All test workers were closed afterward. No audio was uploaded or retained.

- Direct ASR: `Open YouTube and play Lost Stars` retained English spelling;
  `Set a timer for fifteen minutes` retained the spoken numeric words. Cold
  Qwen turn 2.54s, following English turn 0.24s in this run.
- Direct Thai command `ตั้งแจ้งเตือนอีกสิบห้านาที` agreed with Typhoon; cold
  Thai-review startup took 16.64s. This is still a known latency limitation.
- Full VAD/overlap/ASR replay accepted English digit-sequence words and
  `fifteen point seven five` without rewriting them as a potentially incorrect
  telephone number or decimal. Numeric words remain valid transcript text.
- Mixed synthetic `นีว่าช่วยเปิดเพลง Lost Stars` was accepted as
  `นี่ว่าช่วยเปิดเพลง Lost Stars.`; the shorter `เปิดเพลง Lost Stars` lost
  its Thai prefix even without VAD trimming. This is a known model error,
  not a successful exact-transcription test. More owner-labelled recordings
  are needed before claiming improved real-world accuracy or latency.

Upstream model language scope:
https://huggingface.co/Qwen/Qwen3-ASR-1.7B
