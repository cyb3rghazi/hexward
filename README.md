# Hexward

**Bandit findings, explained and fixed — with local LLMs or OpenAI-compatible APIs.**

Hexward is an AI-assisted Python security analysis tool that enhances [Bandit](https://bandit.readthedocs.io/) findings with contextual explanations, false-positive assessment, and minimal remediation suggestions.

Instead of leaving developers with a terse vulnerability warning, Hexward helps answer three questions:

- **What is wrong?** Understand the security issue in the context of your code.
- **Is it actually vulnerable?** Get an AI-assisted assessment of the finding.
- **How can it be fixed?** Receive a suggested minimal code change.

Run models locally using Hugging Face or connect to an OpenAI-compatible API endpoint. You choose where your code context is processed.

\<p align="center">   \<a href="[https://pypi.org/project/hexward/](https://pypi.org/project/hexward/)">\<img src="[https://img.shields.io/pypi/v/hexward?style=for-the-badge&color=blue](https://img.shields.io/pypi/v/hexward?style=for-the-badge\&color=blue)" alt="PyPI version">\</a>   \<a href="[https://pypi.org/project/hexward/](https://pypi.org/project/hexward/)">\<img src="[https://img.shields.io/pypi/pyversions/hexward?style=for-the-badge](https://img.shields.io/pypi/pyversions/hexward?style=for-the-badge)" alt="Python versions">\</a>   \<a href="LICENSE">\<img src="[https://img.shields.io/github/license/cyb3rghazi/hexward?style=for-the-badge](https://img.shields.io/github/license/cyb3rghazi/hexward?style=for-the-badge)" alt="License">\</a>   \<a href="[https://github.com/cyb3rghazi/hexward](https://github.com/cyb3rghazi/hexward)">\<img src="[https://img.shields.io/github/stars/cyb3rghazi/hexward?style=for-the-badge](https://img.shields.io/github/stars/cyb3rghazi/hexward?style=for-the-badge)" alt="GitHub stars">\</a> \</p>

---

## Features

| Feature                   | Description                                                                                |
| ------------------------- | ------------------------------------------------------------------------------------------ |
| AI-assisted analysis      | Converts Bandit findings into understandable security explanations                         |
| False-positive assessment | Classifies findings as likely vulnerabilities, likely false positives, or requiring review |
| Context-aware analysis    | Provides the model with surrounding function, class, or code-window context                |
| Local inference           | Run supported Hugging Face models on your own machine                                      |
| API integration           | Supports OpenAI and compatible API endpoints                                               |
| Ollama compatibility      | Connect to locally hosted models through an OpenAI-compatible endpoint                     |
| Model selection           | Choose and manage Hugging Face models                                                      |
| CPU-friendly default      | Uses a relatively small default model; GPU acceleration is optional                        |
| JSON reports              | Save structured results for further analysis and automation                                |
| Bandit integration        | Use Hexward directly as a Bandit formatter                                                 |
| Graceful degradation      | Bandit findings remain available if AI inference is unavailable                            |

## Installation

Hexward requires Python 3.10 or newer.

### Core installation

```bash
pip install hexward
```

### API provider support

Install the API extra when using OpenAI or an OpenAI-compatible endpoint:

```bash
pip install "hexward[api]"
```

### Local model support

For local Hugging Face inference:

```bash
pip install "hexward[local]"
```

### Everything

Install all optional integrations:

```bash
pip install "hexward[all]"
```

---

## Quick start

### 1. Run a scan

```bash
hexward scan ./myproject/
```

On the first interactive run, Hexward lets you choose between local inference and an API provider.

For automated environments and CI pipelines, explicitly specify the provider.

### 2. API mode

Configure your API key:

```bash
export OPENAI_API_KEY="your-api-key"
```

Run a scan:

```bash
hexward scan ./src \
--provider openai \
--model gpt-4o-mini
```

### 3. OpenAI-compatible endpoints

Hexward can connect to compatible providers such as Groq, OpenRouter, DeepSeek, and Together AI.

Example using Groq:

```bash
hexward scan ./src \
--provider openai \
--model llama-3.1-8b-instant \
--api-base https://api.groq.com/openai/v1 \
--api-key "$GROQ_API_KEY"
```

### 4. Ollama

If Ollama is running locally with an OpenAI-compatible endpoint:

```bash
hexward scan ./src \
--provider openai \
--model qwen2.5-coder:1.5b \
--api-base http://localhost:11434/v1
```

---

## Local model inference

Hexward supports local Hugging Face models, allowing you to analyze code without sending finding context to an external LLM API.

Install local dependencies:

```bash
pip install "hexward[local]"
```

Run a scan:

```bash
hexward scan ./src
```

The default model is:

```text
Qwen/Qwen2.5-Coder-1.5B-Instruct
```

You can also explicitly select CPU execution:

```bash
hexward scan ./src --device-map cpu
```

For supported environments, optional 4-bit quantization can reduce memory requirements:

```bash
hexward scan ./src --load-in-4bit
```

**Note:** The first local run downloads the model weights. The default model download is approximately 3 GB. Subsequent inference can run offline once the required files are available locally. Hardware requirements vary by model and configuration.

### Model management

List available model information:

```bash
hexward models list
```

Select a model:

```bash
hexward models use Qwen/Qwen2.5-Coder-0.5B-Instruct
```

Other examples:

```bash
hexward models use Qwen/Qwen2.5-Coder-3B-Instruct
```

Check the currently selected model:

```bash
hexward models current
```

Reset model selection:

```bash
hexward models reset
```

Hexward supports Hugging Face model identifiers and local model directories, subject to model and runtime compatibility.

---

## Bandit integration

Hexward can also be used as a Bandit formatter.

Run Bandit with Hexward:

```bash
bandit -r ./myproject -f hexward
```

You can use the standard Bandit workflow while receiving Hexward's enhanced analysis.

The package also retains the legacy formatter alias:

```bash
bandit -r ./myproject -f aegis
```

---

## Understanding the output

Hexward enriches individual Bandit findings with three main components.

### Verdict

Each finding receives an AI-assisted classification:

| Verdict                 | Meaning                                                   |
| ----------------------- | --------------------------------------------------------- |
| `true_positive`         | The finding appears to represent a genuine security issue |
| `likely_false_positive` | The finding may not represent an exploitable issue        |
| `needs_review`          | More context or manual investigation is required          |

### Explanation

A contextual explanation of the finding, including why the flagged code may be problematic.

### Suggested remediation

A short fix summary and suggested code intended to address the issue with minimal changes.

### JSON reports

Structured reports are written to:

```text
hexward_output/
```

You can generate a summary from a remediation report:

```bash
hexward summary hexward_output/remediation.json
```

Treat AI-generated classifications and suggested changes as advisory, not as proof that code is secure.

---

## Configuration

Hexward supports configuration through CLI options, environment variables, and a TOML configuration file.

Configuration priority:

1. CLI arguments
2. Environment variables
3. `~/.config/hexward/config.toml`

### Environment variables

| Setting            | Environment variable                  | Default                            |
| ------------------ | ------------------------------------- | ---------------------------------- |
| Provider           | `HEXWARD_PROVIDER`                    | `choose`                           |
| Local model        | `HEXWARD_MODEL`                       | `Qwen/Qwen2.5-Coder-1.5B-Instruct` |
| API model          | `HEXWARD_API_MODEL`                   | `gpt-4o-mini`                      |
| API base URL       | `HEXWARD_API_BASE`                    | OpenAI endpoint                    |
| API key            | `HEXWARD_API_KEY` or `OPENAI_API_KEY` | Not set                            |
| Minimum severity   | `HEXWARD_MIN_SEVERITY`                | `LOW`                              |
| Finding limit      | `HEXWARD_LIMIT`                       | All findings                       |
| Maximum new tokens | `HEXWARD_MAX_NEW_TOKENS`              | `1024`                             |
| 4-bit loading      | `HEXWARD_LOAD_IN_4BIT`                | `false`                            |
| Device map         | `HEXWARD_DEVICE_MAP`                  | `auto`                             |

Inspect the current configuration:

```bash
hexward config show
```

Locate the configuration file:

```bash
hexward config path
```

---

## Privacy and security

Security analysis tools often process sensitive source code. Hexward is designed to give developers control over where that processing happens.

- **No telemetry:** Hexward does not intentionally collect or transmit usage telemetry.
- **Local inference:** With local models, finding context is processed on your machine after model weights have been downloaded.
- **API inference:** When using an external provider, selected finding metadata and source context are sent to that provider. Review its data-retention and privacy policies before use.
- **Model loading:** Hugging Face custom repository code is disabled by default (`trust_remote_code=False`).
- **Human review:** AI-generated verdicts and remediation suggestions can be incorrect. Review findings and suggested changes before applying them.
- **No automatic remediation:** Hexward does not automatically apply or execute generated fixes.

Always treat generated reports and remediation suggestions as untrusted input, particularly when passing them into other tools or automation pipelines.

---

## Development

Clone the repository:

```bash
git clone https://github.com/cyb3rghazi/hexward.git
cd hexward
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it:

**Linux/macOS**

```bash
source .venv/bin/activate
```

**Windows**

```powershell
.venv\Scripts\activate
```

Install development and API dependencies:

```bash
pip install -e ".[dev,api]"
```

Run the test suite:

```bash
pytest -v
```

Validate package metadata:

```bash
python -m build
python -m twine check dist/*
```

---

## Project structure

```text
hexward/
├── .github/
│   └── workflows/
├── hexward/
├── tests/
├── LICENSE
├── MANIFEST.in
├── README.md
└── pyproject.toml
```

---

## Roadmap

Hexward is actively evolving. Areas of continued development include:

- Improving analysis quality and contextual reasoning
- Expanding local model compatibility
- Improving performance and resource efficiency
- Strengthening test coverage and reliability
- Enhancing structured reporting and developer workflows

Feature availability and compatibility may change between releases.

---

## Contributing

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run the test suite.
5. Submit a pull request with a clear description of the changes.

For bugs and feature requests, use [GitHub Issues](https://github.com/cyb3rghazi/hexward/issues).

---

## License

Hexward is released under the [MIT License](LICENSE).

---

## Author

**Cyb3rGhazi**

- GitHub: [@cyb3rghazi](https://github.com/cyb3rghazi)
- Project: [github.com/cyb3rghazi/hexward](https://github.com/cyb3rghazi/hexward)
- PyPI: [pypi.org/project/hexward](https://pypi.org/project/hexward/)

---

\<p align="center">
&#x20; \<strong>Hexward — Understand the finding. Verify the risk. Fix the code.\</strong>
\</p>
