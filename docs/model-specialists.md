# NIVA specialist models

The inspected Mac has 16 GiB RAM. Installed Ollama models at implementation time were qwen2.5:3b, qwen3:8b and qwen2.5vl:3b. No new weights or libraries were installed. No cloud credentials or user provider selection were changed.

## Code

Set CODING_PROVIDER=ollama and CODING_MODEL=qwen2.5-coder:7b after separately installing and testing that model. Coding intents then use the dedicated model; other tasks retain the existing profile routing. Leave CODING_PROVIDER empty to retain existing behavior. A configured but uninstalled model will fail normally, rather than being downloaded or silently moved to cloud.

Qwen3-Coder is supported through the same configurable model name, but the 30B model is not the default on this 16 GiB machine. Model weight size alone does not determine runtime RAM needs.

## Vision

Qwen3-VL family names are recognized, with qwen3-vl:2b as an optional local candidate. The configured vision model remains preferred. Selection uses models actually reported installed by Ollama. Existing local-only controls continue to prohibit cloud vision fallback.

## Retrieval

Optional neural embedding configuration:

    MEMORY_EMBEDDING_PROVIDER=sentence_transformers
    MEMORY_EMBEDDING_MODEL=/absolute/path/to/local/Qwen3-Embedding-0.6B

Optional cross-encoder configuration:

    RETRIEVAL_RERANKER_MODEL=/absolute/path/to/local/bge-reranker-v2-m3
    RETRIEVAL_CANDIDATE_LIMIT=24

These require a compatible sentence-transformers installation and previously downloaded model files. Both loaders use local_files_only=True and trust_remote_code=False. No automatic package/model download occurs. Restart the backend after configuring/installing models. The reranker loads lazily on first retrieval and processes at most 24 candidates by default, with bounded text lengths and small batches. Failure falls back to existing ranking.

The cross-encoder adapter is for compatible sequence-classification models such as BGE, **not** a claim that Qwen3-Reranker's specialized yes/no scoring is implemented. Qwen3 embedding is supported through sentence-transformers-compatible local weights. Validate Thai/code quality on your actual projects before enabling broadly.

Project search reranks keyword-matched candidates; this is not a full vector index and cannot recover files with no lexical matches yet. Memory retrieval retains project/topic/expiry/privacy filtering before reranking. Hashed fallback features are not a neural model.

GET /runtime/model-roles reports actual installed/local-load status separately from configured names. Configured does not mean installed, healthy or benchmarked. This endpoint does not load models.
