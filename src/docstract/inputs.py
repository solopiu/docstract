"""Input handling: turn a file into plain text.

- .txt / .md: read directly (works anywhere — and mirrors the eval fixtures).
- .jpg / .jpeg / .png / .heic: OCR via Apple's Vision framework (macOS only,
  `ocr` extra). This is deliberately the same OCR engine available on iOS
  (VNRecognizeTextRequest), so OCR behavior carries over to the phone port.
"""

from __future__ import annotations

from pathlib import Path

TEXT_SUFFIXES = {".txt", ".md"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic"}


def read_input(path: str | Path) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    suffix = p.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        return p.read_text(encoding="utf-8")
    if suffix in IMAGE_SUFFIXES:
        return ocr_image(p)
    raise ValueError(
        f"Unsupported input type '{suffix}'. Supported: "
        f"{sorted(TEXT_SUFFIXES | IMAGE_SUFFIXES)}"
    )


def ocr_image(path: Path) -> str:  # pragma: no cover - macOS only
    """OCR an image with Apple Vision. Requires macOS and the `ocr` extra."""
    try:
        import Quartz
        import Vision
    except ImportError as e:
        raise ImportError(
            "Image input needs Apple's Vision framework (macOS only). "
            "Run `mise run setup` on a Mac, or pass a .txt file instead."
        ) from e

    url = Quartz.CFURLCreateWithFileSystemPath(
        None, str(path.resolve()), Quartz.kCFURLPOSIXPathStyle, False
    )
    src = Quartz.CGImageSourceCreateWithURL(url, None)
    if src is None:
        raise ValueError(f"Could not read image: {path}")
    image = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)

    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(True)
    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(image, None)
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError(f"Vision OCR failed: {error}")

    lines = []
    for observation in request.results() or []:
        candidate = observation.topCandidates_(1)
        if candidate and len(candidate) > 0:
            lines.append(str(candidate[0].string()))
    return "\n".join(lines)
