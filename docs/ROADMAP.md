# Roadmap

Phase 1 (this repo) builds and *measures* the extraction pipeline on a Mac,
where iteration is fast. Each later phase reuses the layer below it.

## Phase 1 — Pipeline core (done in v0.1)

- Schema-driven extraction (receipt, invoice), prompted strategy with
  validate-and-retry, normalization, cross-field checks.
- Heuristic baseline, seeded synthetic EN/IT eval set, per-field accuracy harness.
- Apple Vision OCR for image inputs on macOS.

## Phase 1.5 — Hardening (next)

- **Real data:** add SROIE (scanned receipts + ground truth) behind the same
  `(text, ground_truth)` eval interface; report synthetic vs real side by side.
- **OCR-noise robustness:** a corruption layer over the synthetic generator
  (character swaps, dropped lines, merged columns) to measure degradation curves.
- **Constrained decoding bake-off:** prompted vs Outlines-constrained on the same
  eval — accuracy, latency, failure modes. Publish the numbers in the README.
- **Model sweep:** 0.5B → 7B at 4/8-bit; accuracy-vs-latency table per model.

## Phase 2 — iPhone port (the point)

A Swift package + demo app: photograph a receipt, get a typed record, fully
offline.

- OCR: VisionKit / `VNRecognizeTextRequest` — same engine as Phase 1, so OCR
  behavior is already characterized.
- Inference: MLX Swift (`mlx-swift-lm`); constrained decoding via
  `mlx-swift-structured` (XGrammar), which by then doubles as the
  production-grade version of the Phase 1 `constrained` strategy.
- Port targets, in order: prompt builder, JSON repair, normalizers, validators,
  retry loop. All pure logic, all already specified by the Python tests —
  the Python test fixtures become the Swift test fixtures.
- New, phone-specific work: model lifecycle (download/cache/evict), memory
  budget, thermal behavior under repeated extractions.

## Phase 3 — Depth

- More document types: medical lab reports, utility bills, parking/toll receipts
  (each is one pydantic/Swift schema, thanks to the registry design).
- On-device LoRA: specialize a small model on receipt extraction; measure whether
  a tuned 0.5B beats a stock 3B (smaller + better is the headline if true).
- Batch mode: point at a folder/photo library, get a CSV/Parquet ledger —
  the bridge from "extractor" to "personal finance dataset, offline".
