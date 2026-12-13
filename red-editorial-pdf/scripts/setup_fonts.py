#!/usr/bin/env python3
"""Optional helper to download 100% open-source (SIL OFL 1.1) editorial fonts.

Downloads into `<skill_root>/assets/fonts/`:
  - LXGW WenKai Regular & Medium (霞鹜文楷, SIL OFL 1.1)
  - JetBrains Mono Regular (SIL OFL 1.1)

No proprietary font binaries are bundled in the Git repository.
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

FONT_SOURCES: list[tuple[str, str]] = [
    (
        "LXGWWenKai-Regular.ttf",
        "https://github.com/lxgw/LxgwWenKai/releases/download/v1.520/LXGWWenKai-Regular.ttf",
    ),
    (
        "LXGWWenKai-Medium.ttf",
        "https://github.com/lxgw/LxgwWenKai/releases/download/v1.520/LXGWWenKai-Medium.ttf",
    ),
    (
        "JetBrainsMono-Regular.ttf",
        "https://github.com/JetBrains/JetBrainsMono/raw/master/fonts/ttf/JetBrainsMono-Regular.ttf",
    ),
]


def main() -> None:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in FONT_SOURCES:
        dest = FONTS_DIR / filename
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"[SKIP] {filename} already exists ({dest.stat().st_size / 1024 / 1024:.1f} MB)")
            continue
        print(f"[GET ] {filename} <- {url}")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"[DONE] {filename} ({dest.stat().st_size / 1024 / 1024:.1f} MB)")
        except Exception as exc:
            print(f"[FAIL] {filename}: {exc}", file=sys.stderr)
            if dest.exists():
                dest.unlink()
            sys.exit(1)
    print(f"\nAll open-source fonts ready in: {FONTS_DIR}")


if __name__ == "__main__":
    main()
