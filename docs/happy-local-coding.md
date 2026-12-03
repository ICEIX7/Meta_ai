# Happy + Codex + Qwen

## NIVA Coding Route

Voice/text coding goals use `PROJECT_AGENT_PLANNER=codex_qwen` by default.
Qwen analyzes selected project evidence in Ollama. Codex CLI reviews that advice
and returns a structured plan. NIVA performs scoped actions through existing
approval, revision, cancellation and test/diff verification checks. Claude is no
longer called by this route or the launcher.

Codex runs in a temporary directory with a read-only sandbox, shell execution,
apps, JS REPL, multi-agent and web search disabled, user config/rules ignored and
ephemeral sessions. A model response is not proof an edit or test happened.
Unexpected execution events, incomplete output and failed turns are rejected.
The context consent explicitly names Codex/OpenAI; old Claude consent is not valid.

## Model Readiness

The owner clarified that Qwen runs on this Mac, not another host. Defaults:

```dotenv
PROJECT_AGENT_PLANNER=codex_qwen
CODEX_CLI_COMMAND=codex
CODING_QWEN_MODEL=qwen3:8b
CODING_QWEN_BASE_URL=http://127.0.0.1:11434
```

This Mac has 16 GiB memory and has `qwen3:8b`, `qwen2.5:3b`, `qwen2.5vl:3b`.
The owner chose the installed `qwen3:8b` for this machine. Qwen3.6 is not installed. Standard Qwen3.6 tags checked in the official library
are approximately 18-24 GB of model files, before runtime memory overhead.
Do not automatically download those larger models. The pipeline stops on missing
Qwen, without substituting a different model. No model pull is performed by the planner.

Set `PROJECT_AGENT_PLANNER=niva` to use the previous native planner instead.

## Mobile

```sh
bash scripts/happy-local.sh login
bash scripts/happy-local.sh pair
bash scripts/happy-local.sh start
```

`login` uses Codex. `start` runs `happy codex`. Happy pairing is separate from
Codex account login. Select Mobile App and scan the real QR in Happy. Never
commit or publicly share pairing material. The launcher uses bundled Node 24 if
available and locates bundled Codex; it does not change the shell default Node
or disable approval protections.

Happy mobile conversations remain separate from NIVA conversations. Pairing and
a real mobile task have not been verified. No inbound SSH is needed and neither
NIVA nor Ollama is publicly exposed. A future remote inference host should use
an owner-approved SSH tunnel to a loopback port, never public plaintext Ollama.

## Advisor Helper

```sh
node scripts/ask-local-qwen.mjs qwen3:8b < task-excerpt.txt
```

Only supplied non-secret text is sent to loopback Ollama. The helper never reads
repository files automatically or executes answers. Missing models fail without
installation or substitution.

Official sources:
- https://learn.chatgpt.com/docs/non-interactive-mode
- https://happy.engineering/docs/quick-start/
- https://ollama.com/library/qwen3.6
