# Model roles

Opt-in configuration; existing keys and provider selections are unchanged.

- `PRIMARY_PROVIDER=openai` or `compatible` selects one main text model for non-trivial tasks. Simple desktop/browser actions use local Ollama. Vision keeps its existing separate pipeline.
- An explicitly configured `CODING_PROVIDER` and `CODING_MODEL` take priority for coding work, including when a primary provider is configured. Specialist routes use `custom` so profile application cannot replace the selected specialist model.
- For Claude, use the existing OpenAI-compatible gateway with its configured Claude model identifier, key and endpoint. This is not native Anthropic API support.
- `REVIEW_PROVIDER=compatible`, `openai` or `ollama` enables an optional read-only second opinion on coding and page-analysis results. Choose a provider different from the main provider. Model names remain explicitly configured, not auto-selected.
- `REVIEW_TIMEOUT_SECONDS=15` bounds the additional wait. One review call, no tools, no automatic retries. Reviewer failure preserves the primary result with an explicit warning.
- Each request must explicitly include both `context_share_approved=true` and `secondary_review_approved=true`. The desktop does not currently request secondary-review consent, so it does not send data to the reviewer automatically. API callers must disclose the recipient before setting these flags.
- `local_only=true` prevents secondary review. It is NOT a full offline mode: existing interpretation, vision and primary pipelines may still use cloud services. For private work, configure those pipelines locally too.
- Review includes bounded task, answer and tool-result excerpts, not the full context inventory. Treat review as advice, never execution evidence or approval.
- Whisper/ASR and the Thai interpretation assistant remain separate from the task executor. Typhoon's existing text-model role is preserved unless this opt-in primary routing is enabled.

Restart the backend after configuration changes. No models are downloaded and no new credentials are created by this feature.
