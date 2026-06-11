# docstract

**Offline structured extraction: documents in, typed JSON out. No cloud.**

docstract reads a document (a receipt, an invoice…) and turns it into a validated,
typed JSON record — using a small open LLM running **entirely on your machine**
via [MLX](https://github.com/ml-explore/mlx). Nothing ever leaves your device:
no API keys, no per-call costs, no GDPR headache.

```text
┌─────────────┐   ┌─────────┐   ┌──────────────────────┐   ┌─────────────────────┐
│ .txt / .md  │──▶│  text   │──▶│  local LLM (MLX)     │──▶│ normalize + validate │──▶ typed JSON
│ image (OCR) │   └─────────┘   │  schema in prompt,   │   │ (pydantic, retries,  │
└─────────────┘                 │  greedy decoding     │   │  cross-field checks) │
                                └──────────────────────┘   └─────────────────────┘
```

Why this is interesting engineering and not just an LLM wrapper:

- **Reliability loop.** Small quantized models don't reliably emit valid JSON.
  docstract validates every output against a [pydantic](https://docs.pydantic.dev)
  schema and, on failure, feeds the validation error back to the model and retries.
  An experimental grammar-constrained mode ([Outlines](https://github.com/dottxt-ai/outlines))
  masks invalid tokens at decode time.
- **Normalization.** Real documents are messy: `14/05/2026` vs `2026-05-14`,
  `1.234,56` vs `1,234.56`. Type-aware normalizers fix this deterministically,
  after the model — never trust an LLM with arithmetic or date formats.
- **Cross-field checks.** Do the line items actually sum to the total? Mismatches
  become warnings on the result, so downstream code can route documents to review.
- **Measurable.** A seeded synthetic dataset (English + Italian receipts) and a
  field-level accuracy harness let you compare models, quantizations and prompts
  with numbers instead of vibes — including against a rule-based baseline.

---

## Requirements

| What you want to do | What you need |
|---|---|
| Run the pipeline, tests, eval baseline | Any machine (macOS/Linux), nothing else |
| Run the actual local LLM | A Mac with Apple Silicon (M1 or newer), ~8 GB free RAM, ~2 GB disk for the model |
| OCR image inputs (.jpg/.png/.heic) | macOS (uses Apple's Vision framework — the same OCR engine as on iPhone) |

You do **not** need Python, uv, or anything else pre-installed. mise handles all of it.

## Step-by-step setup (first time, from zero)

**1. Install mise** — a tool manager that installs the right Python and uv versions
in an isolated, per-project way (nothing touches your system Python):

```bash
curl https://mise.run | sh
```

Then activate it in your shell (zsh is the macOS default):

```bash
echo 'eval "$(~/.local/bin/mise activate zsh)"' >> ~/.zshrc
source ~/.zshrc
```

(Other shells / installation methods: see the [mise docs](https://mise.jdx.dev/getting-started.html).)

**2. Get the code** and enter the directory:

```bash
git clone https://github.com/YOUR_USERNAME/docstract.git
cd docstract
```

**3. Trust the project config and install the toolchain** (Python 3.12 + uv,
downloaded into mise's own directory):

```bash
mise trust
mise install
```

**4. Create the environment and install dependencies.** This creates a `.venv`
inside the project and installs everything into it — your system stays clean:

```bash
mise run setup
```

On a Mac this also installs `mlx-lm` (the LLM runtime) and the OCR bindings.
On Linux those extras are skipped automatically and only the portable parts install.

**5. Smoke test — no model needed.** Extract the bundled sample receipt with the
rule-based baseline:

```bash
mise run demo-offline
```

You should see a JSON record with the merchant, date, total, and payment method.

**6. The real thing — local LLM (Apple Silicon Macs).** First run downloads
Qwen2.5-3B-Instruct (4-bit, ~1.8 GB) from Hugging Face, then everything is offline:

```bash
mise run demo        # English receipt
mise run demo-it     # Italian receipt — note items, IVA, comma decimals
```

**7. Run it on your own documents:**

```bash
# A text file, anywhere:
uv run docstract extract path/to/document.txt --schema receipt

# A photo of a receipt (macOS — OCR happens locally via Apple Vision):
uv run docstract extract path/to/photo.jpg --schema receipt

# An invoice instead of a receipt:
uv run docstract extract samples/fattura_it.txt --schema invoice

# Save the full result (record + warnings + attempt count) to a file:
uv run docstract extract photo.jpg --schema receipt --json-out result.json
```

**8. Measure it.** Run the evaluation on 25 seeded synthetic receipts:

```bash
mise run eval        # rule-based baseline — runs anywhere, instant
mise run eval-mlx    # local LLM — Apple Silicon
```

You get a per-field accuracy table (merchant, date, total, line items, …).
The interesting number is the gap between the two: that's what the LLM buys you.

**9. Run the test suite** (runs on any machine, no model required):

```bash
mise run test
```

## CLI reference

```bash
uv run docstract --help
uv run docstract extract --help
uv run docstract schemas                      # list available document schemas
uv run docstract eval --n 50 --extractor mlx  # bigger eval run
```

Useful flags for `extract`:

- `--extractor mlx|heuristic` — local LLM vs rule-based baseline (default: `mlx`)
- `--model <hf-id>` — any MLX-converted model from the
  [mlx-community](https://huggingface.co/mlx-community) hub
  (default: `mlx-community/Qwen2.5-3B-Instruct-4bit`)
- `--strategy prompted|constrained` — `prompted` (default) uses the
  generate→validate→retry loop; `constrained` is experimental grammar-constrained
  decoding via Outlines

## Adding a new document type

1. Create a pydantic model in `src/docstract/schemas/` (look at `receipt.py` —
   field descriptions matter, they go into the prompt).
2. Register it in `src/docstract/schemas/registry.py`.

That's it: `docstract extract file.txt --schema yourtype` now works. No prompt
engineering per type — the schema *is* the prompt.

## Project layout

```
mise.toml                  # toolchain + all tasks (mise tasks to list)
pyproject.toml             # uv-managed dependencies; macOS extras auto-skip elsewhere
samples/                   # bundled EN/IT receipts and an Italian invoice
src/docstract/
  schemas/                 # document types as pydantic models + registry
  inputs.py                # .txt passthrough, image OCR via Apple Vision (macOS)
  extractor.py             # heuristic baseline + MLX LLM (prompted/constrained)
  validate.py              # normalizers, JSON repair, cross-field checks
  pipeline.py              # orchestration
  eval/                    # seeded synthetic dataset, metrics, runner
  cli.py                   # typer CLI
tests/                     # portable test suite (+ opt-in mlx-marked tests)
docs/ARCHITECTURE.md       # design decisions and why
docs/ROADMAP.md            # where this goes: iPhone port, real datasets, more types
```

## Troubleshooting

- **`mise: command not found`** — the activation line isn't in your shell config;
  redo step 1 and open a new terminal.
- **`mlx-lm is not installed`** — you're on Linux/Intel, or skipped `mise run setup`.
  The LLM path needs Apple Silicon; everything else works with `--extractor heuristic`.
- **First `mise run demo` is slow** — it's downloading the model (~1.8 GB), once.
  Models are cached in `~/.cache/huggingface`.
- **Out-of-memory / very slow generation** — try a smaller model, e.g.
  `--model mlx-community/Qwen2.5-1.5B-Instruct-4bit`.
- **A field comes out wrong** — run `mise run eval-mlx` first: per-field accuracy
  tells you whether it's systematic (prompt/schema problem) or one bad document.

## Roadmap (short version)

Phase 2 is the point of the architecture: porting the pipeline to **iPhone** —
Swift package, VisionKit OCR (same engine already used here), MLX Swift for
inference, grammar-constrained decoding via XGrammar. Plus real scanned-receipt
datasets (SROIE) behind the same eval interface, more document types, and
on-device LoRA specialization. Details and reasoning in
[docs/ROADMAP.md](docs/ROADMAP.md).

## License

MIT — see [LICENSE](LICENSE).
