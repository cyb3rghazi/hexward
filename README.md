# Hexward

**Bandit findings, explained and fixed — by a local LLM or any OpenAI-compatible API.**

Bandit finds the issues. Hexward adds the surrounding code context and asks an LLM for a clear explanation, a true/false-positive verdict, and a minimal suggested fix. Local inference can keep source context on your machine; API mode sends selected context to your configured provider.

```bash
pip install hexward          # lightweight core; choose API or local on first interactive run
pip install 'hexward[local]' # + local Hugging Face models (CPU/GPU)
```

```bash
hexward scan myproject/
# or as a Bandit formatter
bandit -r myproject -f hexward
```

## Why Hexward?

| Pain | What Hexward does |
|------|---------------------|
| Bandit output is terse and easy to ignore | Human-readable explanation + concrete fix |
| Many findings are false positives | Explicit verdict: `true_positive` / `likely_false_positive` / `needs_review` |
| Cloud LLMs send your code off-box | **Local models** run entirely in-process (or point at your own Ollama/vLLM) |
| Big models need big GPUs | Default model is **1.5B** and runs on CPU; 4-bit quant optional |

Aimed at **Python developers and AI engineers** who already use Bandit (or want a one-command security pass on their code).

## Quick start

### 1. API mode (zero heavy deps)

```bash
pip install hexward
export OPENAI_API_KEY=...
hexward scan ./src --provider openai --model gpt-4o-mini
```

Works with any OpenAI-compatible endpoint:

```bash
# Groq, OpenRouter, DeepSeek, Together, etc.
hexward scan . --provider openai --model llama-3.1-8b-instant \
  --api-base https://api.groq.com/openai/v1 --api-key $GROQ_API_KEY

# Local Ollama
hexward scan . --provider openai --model qwen2.5-coder:1.5b \
  --api-base http://localhost:11434/v1
```

### 2. Local model (CPU-friendly)

```bash
pip install 'hexward[local]'
hexward scan ./src                  # uses Qwen2.5-Coder-1.5B by default
hexward scan ./src --device-map cpu # force CPU
hexward scan ./src --load-in-4bit   # less RAM (needs bitsandbytes)
```

First local run downloads the model once (~3 GB for the default). After that, inference can run offline. Local model dependencies are optional and may require platform-specific setup.

On the first interactive scan, Hexward asks whether to use a local model or an OpenAI-compatible API and remembers the choice. For automation or CI, always pass `--provider` explicitly.

## Choose / manage local models

```bash
hexward models list
hexward models use Qwen/Qwen2.5-Coder-0.5B-Instruct   # tiniest
hexward models use Qwen/Qwen2.5-Coder-3B-Instruct     # better quality
hexward models current
hexward models reset
```

Any Hugging Face model id or a local folder of weights works.

## Output

Each finding gets:

- **Verdict** — `true_positive` | `likely_false_positive` | `needs_review`
- **Explanation** — why it matters in this code
- **Fix summary** + **suggested code** (minimal change)

JSON reports are written under `hexward_output/` for further tooling.

```bash
hexward summary hexward_output/remediation.json
```

## Configuration

Priority: CLI flags → environment variables → `~/.config/hexward/config.toml`.

| Setting | Env var | Default |
|---------|---------|---------|
| Provider | `HEXWARD_PROVIDER` | `choose` (interactive first run) |
| Local model | `HEXWARD_MODEL` | `Qwen/Qwen2.5-Coder-1.5B-Instruct` |
| API model | `HEXWARD_API_MODEL` | `gpt-4o-mini` |
| API base | `HEXWARD_API_BASE` | (OpenAI) |
| API key | `HEXWARD_API_KEY` or `OPENAI_API_KEY` | — |
| Min severity | `HEXWARD_MIN_SEVERITY` | `LOW` |
| Limit | `HEXWARD_LIMIT` | (all) |
| Max tokens | `HEXWARD_MAX_NEW_TOKENS` | `1024` |
| 4-bit load | `HEXWARD_LOAD_IN_4BIT` | `false` |
| Device map | `HEXWARD_DEVICE_MAP` | `auto` |

```bash
hexward config show
hexward config path
```

## Bandit plugin

```bash
bandit -r mycode -f hexward
# legacy alias still works
```

## Security and privacy notes

- Hexward scans local source files with Bandit and supplies selected finding context to the configured model.
- With an external API provider, finding metadata and source context are transmitted to that provider. Review its retention and privacy terms before use.
- Local inference keeps prompts on the machine after model weights have been downloaded; downloading weights contacts the model host.
- Hugging Face custom repository code is disabled (`trust_remote_code=False`). Models requiring custom code are not supported by default.
- LLM verdicts and code are advisory and may be incorrect. Review every suggested change; Hexward never applies or executes generated fixes.
- Treat reports and generated remediation as untrusted input, especially before sharing or feeding them into other automation.

## Design notes

- **No telemetry.** Code and findings never leave your machine unless *you* choose an external API.
- **AST context** — the model sees the enclosing function/class (or a small window), not just the flagged line.
- **Minimal fixes** — the system prompt asks for the smallest change that resolves the finding.
- **Graceful degradation** — if the LLM cannot be loaded, Bandit findings are still shown.

## Install from source

```bash
git clone https://github.com/cyb3rghazi/hexward
cd hexward
pip install -e ".[local,dev]"
pytest
```

## License

MIT.
