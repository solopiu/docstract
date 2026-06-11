# Architecture

## The shape of the problem

Structured extraction with a small local model is a *reliability* problem, not a
capability problem. A 3B 4-bit model can read a receipt; what it cannot do is
guarantee valid JSON, consistent date formats, or arithmetic. The architecture
therefore puts deterministic code around the model on both sides:

```
input ──▶ OCR/passthrough ──▶ LLM (schema-guided) ──▶ JSON repair ──▶ normalize ──▶ pydantic validate ──▶ cross-field checks
                                   ▲                                                      │
                                   └────────── retry with validation error ◀─────────────┘
```

## Decisions and why

**Pydantic models are the single source of truth.** The same model class produces
the JSON Schema in the prompt, validates the output, and types the result. Adding
a document type is one file + one registry line. No per-type prompt engineering.

**Prompted + validate + retry is the default; constrained decoding is a flag.**
Grammar-constrained decoding (masking invalid tokens at decode time) guarantees
schema-valid output and is clearly where this ends up — but the library APIs on
MLX are still moving, and constrained decoding guarantees *structure*, not
*content*: you still need normalization, cross-field checks, and evaluation.
The retry loop is dependable today and ports 1:1 to Swift. The `constrained`
strategy exists behind a flag so the comparison can be measured, not argued.

**Normalization happens after the model, in code.** Dates (`14/05/2026`,
`14.05.2026`, `2026-05-14`), European vs US decimal conventions (`1.234,56` vs
`1,234.56`), currency symbols. The prompt *asks* for ISO/decimal output, the
normalizers *enforce* it. Deterministic code beats instructions for anything
deterministic.

**Cross-field checks produce warnings, not failures.** Line items not summing to
the total usually means one missed item — the record is still mostly useful.
Warnings let downstream code route documents to human review instead of
discarding them. (Hard schema violations, by contrast, do fail and trigger the
retry loop.)

**Greedy decoding.** Extraction wants determinism. Temperature 0, always.

**The heuristic extractor is load-bearing.** A regex baseline (first line =
merchant, regex for total/date/payment) does three jobs: it is the floor the LLM
must beat in eval, it makes the whole pipeline testable on machines without
Apple Silicon, and it keeps the `Extractor` interface honest — anything that
maps `(text, schema) -> dict` plugs in.

**Synthetic eval data, seeded.** Exact ground truth for free, reproducible runs,
no licensing issues, and bilingual (EN/IT) coverage of the messy parts (comma
decimals, IVA, day-first dates). The known limitation: synthetic receipts are
cleaner than OCR output from a crumpled scontrino. Real datasets (SROIE) slot in
behind the same `(text, ground_truth)` interface — see ROADMAP.

**OCR via Apple Vision, deliberately.** macOS and iOS share
`VNRecognizeTextRequest`. Using it now means OCR behavior measured on the Mac
carries over to the iPhone port unchanged.

**All Apple-only imports are deferred.** The package imports and the test suite
passes on Linux; only the code paths that need MLX/Vision require a Mac. This is
what keeps CI on free GitHub runners.

## What the eval measures (and doesn't)

Per-field exact-match accuracy with type-aware comparison: 1-cent tolerance on
amounts, case/whitespace-insensitive strings, count + matched-pairs scoring for
line items. Per-field numbers make regressions diagnosable ("dates broke")
rather than a single opaque score. It does not yet measure: latency/energy on
device, robustness to OCR noise, or hallucinated-but-plausible values beyond
field mismatches. All three are roadmap items, in that order.
