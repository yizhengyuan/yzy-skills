#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "weasyprint>=60.0",
#   "pypdf>=4.0",
#   "pymupdf>=1.24",
#   "markdown-it-py>=3.0",
# ]
# ///
"""Warm Parchment & Vermilion-Orange Large-Print Editorial A4 PDF Renderer.

Supports two publication-ready A4 layouts:
1. One-Pager Mode (`--mode onepager`):
   - Strict single-page A4 summary PDF + optional 200 DPI PNG export.
   - No cover page, no TOC, no bottom footer by default; balanced top/bottom
     whitespace (`|bottom_gap - top_margin| <= 8pt` target).
   - Supports executive summary box, KPI metric row, 2x2 equal-height cards,
     `<colgroup>` tables with P0/P1/P2 badges, inline true-pt SVGs, and closing takeaway.
2. Multi-Page Report Mode (`--mode report`, default):
   - Merged Page 1 (Cover + large page-numberless TOC + 3-column bottom meta).
   - No top-right running header on pages 2+; clean centered page footer.
   - Auto-numbered chapters matching TOC verbatim, 2x2 cards, FAQ cards, inline SVGs.

Hard Editorial Constraints & Automated QA:
- Warm parchment (#f5f4ed) + ivory cards (#faf9f5) + Vermilion (#A63429) &
  Terracotta (#D4652F) solid-Hex palette (zero `rgba()`).
- Strict global font-size floor >= 12.00pt across ALL text, tables, badges,
  footers, and inline SVG diagrams (`--strict-font`).
- Automated checks for unparsed `**`, font floor, embedded fonts, single-page
  overflow, tail-text clipping, and visual top/bottom whitespace balance.

Usage:
  uv run scripts/render_red_editorial_pdf.py \\
    --mode onepager \\
    --input references/onepager_example.md \\
    --output output/onepager.pdf \\
    --export-png \\
    --strict-font --strict-onepage
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path


def _bootstrap_macos_homebrew_dyld() -> None:
    """Auto-configure Homebrew shared library paths for WeasyPrint on macOS before import."""
    if sys.platform != "darwin" or os.environ.get("_RED_EDITORIAL_REEXEC") == "1":
        return
    candidates = [p for p in ("/opt/homebrew/lib", "/usr/local/lib") if Path(p).is_dir()]
    if not candidates:
        return
    existing = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    parts = [p for p in existing.split(":") if p]
    missing = [c for c in candidates if c not in parts]
    if not missing:
        return
    for c in reversed(missing):
        parts.insert(0, c)
    env = os.environ.copy()
    env["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(parts)
    env["_RED_EDITORIAL_REEXEC"] = "1"
    os.execvpe(sys.executable, [sys.executable, *sys.argv], env)


_bootstrap_macos_homebrew_dyld()

import pymupdf  # noqa: E402
from markdown_it import MarkdownIt  # noqa: E402
from pypdf import PdfReader, PdfWriter  # noqa: E402
from weasyprint import HTML  # noqa: E402

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOCAL_FONTS_DIR = SKILL_ROOT / "assets" / "fonts"
CN_NUMS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]

# Known local font files mapped to (CSS family, weight, format)
KNOWN_FONT_FILES: list[tuple[str, str, str, str]] = [
    ("LXGWWenKai-Regular.ttf", "LXGW WenKai", "400", "truetype"),
    ("LXGWWenKai-Medium.ttf", "LXGW WenKai", "500", "truetype"),
    ("LXGWWenKai-Bold.ttf", "LXGW WenKai", "700", "truetype"),
    ("SourceHanSerifSC-Regular.otf", "Source Han Serif SC", "400", "opentype"),
    ("SourceHanSerifSC-SemiBold.otf", "Source Han Serif SC", "500", "opentype"),
    ("SourceHanSerifSC-Medium.otf", "Source Han Serif SC", "500", "opentype"),
    ("SourceHanSerifCN-Regular.otf", "Source Han Serif SC", "400", "opentype"),
    ("SourceHanSerifCN-Medium.otf", "Source Han Serif SC", "500", "opentype"),
    ("NotoSerifSC-Regular.ttf", "Noto Serif CJK SC", "400", "truetype"),
    ("NotoSerifSC-Medium.ttf", "Noto Serif CJK SC", "500", "truetype"),
    ("TsangerJinKai02-W04.ttf", "TsangerJinKai02", "400", "truetype"),
    ("TsangerJinKai02-W05.ttf", "TsangerJinKai02", "500", "truetype"),
    ("JetBrainsMono-Regular.ttf", "JetBrains Mono", "400 500", "truetype"),
    ("JetBrainsMono.woff2", "JetBrains Mono", "400 500", "woff2"),
]


def discover_fonts(fonts_dir: Path | None) -> tuple[str, list[str], list[str]]:
    """Scan local font directory and emit @font-face rules only for present files."""
    search_dirs: list[Path] = []
    if fonts_dir:
        search_dirs.append(fonts_dir)
    env_dir = os.environ.get("RED_EDITORIAL_FONTS_DIR")
    if env_dir:
        search_dirs.append(Path(env_dir).expanduser())
    if DEFAULT_LOCAL_FONTS_DIR not in search_dirs:
        search_dirs.append(DEFAULT_LOCAL_FONTS_DIR)

    rules: list[str] = []
    serif_families: list[str] = []
    mono_families: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()

    for d in search_dirs:
        if not d.is_dir():
            continue
        for fname, family, weight, fmt in KNOWN_FONT_FILES:
            fp = d / fname
            if fp.is_file() and (family, weight) not in seen_pairs:
                seen_pairs.add((family, weight))
                rules.append(
                    f'  @font-face {{\n'
                    f'    font-family: "{family}";\n'
                    f'    src: url("{fp.resolve().as_uri()}") format("{fmt}");\n'
                    f'    font-weight: {weight};\n'
                    f'    font-style: normal;\n'
                    f'  }}'
                )
                if family == "JetBrains Mono":
                    if family not in mono_families:
                        mono_families.append(family)
                elif family not in serif_families:
                    serif_families.append(family)

    return "\n".join(rules), serif_families, mono_families


def build_font_stacks(serif_loaded: list[str], mono_loaded: list[str]) -> tuple[str, str]:
    base_serif = [
        "LXGW WenKai",
        "Source Han Serif SC",
        "Noto Serif CJK SC",
        "TsangerJinKai02",
        "Songti SC",
        "STSong",
        "SimSun",
        "Georgia",
        "serif",
    ]
    serif_list: list[str] = []
    for f in [*serif_loaded, *base_serif]:
        if f not in serif_list:
            serif_list.append(f)

    base_mono = [
        "JetBrains Mono",
        "SF Mono",
        "Consolas",
        *serif_list[:4],
        "monospace",
    ]
    mono_list: list[str] = []
    for f in [*mono_loaded, *base_mono]:
        if f not in mono_list:
            mono_list.append(f)

    def _quote(f: str) -> str:
        return f if f in ("serif", "sans-serif", "monospace") else f'"{f}"'

    return ", ".join(_quote(f) for f in serif_list), ", ".join(_quote(f) for f in mono_list)


def build_css(
    mode: str,
    running_title: str,
    font_face_css: str,
    serif_stack: str,
    mono_stack: str,
    consensus_card_height: str = "auto",
    show_footer: bool = False,
    page_margin: str | None = None,
    extra_css: str = "",
) -> str:
    if consensus_card_height and consensus_card_height.lower() != "auto":
        consensus_grid_rows = ""
        consensus_card_height_css = f"height: {consensus_card_height};"
    else:
        consensus_grid_rows = "grid-auto-rows: 1fr; align-items: stretch;"
        consensus_card_height_css = "min-height: 0;" if mode == "onepager" else "min-height: 156pt;"

    if mode == "onepager":
        margin_css = page_margin or "12mm 13mm 12mm 13mm"
        footer_content = (
            f'"第 " counter(page) " 页  ·  {running_title}"'
            if (show_footer and running_title)
            else '""'
        )
        page_rules = f"""
  @page {{
    size: A4;
    margin: {margin_css};
    background: #f5f4ed;
    @top-right {{ content: ""; }}
    @bottom-center {{
      content: {footer_content};
      font-family: {serif_stack};
      font-size: 12pt;
      color: #6b6a64;
    }}
  }}
"""
    else:
        margin_css = page_margin or "15mm 14mm 16mm 14mm"
        footer_text = f'"第 " counter(page) " 页  ·  {running_title}"' if running_title else '"第 " counter(page) " 页"'
        page_rules = f"""
  @page {{
    size: A4;
    margin: {margin_css};
    background: #f5f4ed;
    @top-right {{ content: ""; }}
    @bottom-center {{
      content: {footer_text};
      font-family: {serif_stack};
      font-size: 12pt;
      color: #6b6a64;
    }}
  }}

  @page:first {{
    margin: 15mm 15mm 15mm 15mm;
    @top-right {{ content: ""; }}
    @bottom-center {{ content: ""; }}
  }}
"""

    onepager_overrides = """
  /* ========== 一页纸单页模式专属紧凑而舒展的排版节奏 ========== */
  body.mode-onepager {
    font-size: 12.2pt;
    line-height: 1.46;
  }
  .op-header {
    border-left: 4pt solid var(--brand);
    padding-left: 11pt;
    margin-bottom: 9.5pt;
  }
  .op-title {
    font-size: 20pt;
    font-weight: 500;
    color: var(--near-black);
    line-height: 1.22;
    letter-spacing: 0.2pt;
  }
  .op-subtitle {
    font-size: 12.2pt;
    color: var(--olive);
    line-height: 1.4;
    margin-top: 3pt;
  }
  .op-meta-row {
    margin-top: 4pt;
    font-size: 12pt;
    color: var(--stone);
    line-height: 1.36;
  }
  .op-meta-sep {
    color: var(--border);
    margin: 0 6pt;
  }
  .op-summary {
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-left: 3.4pt solid var(--brand);
    border-radius: 5pt;
    padding: 8pt 12pt;
    margin: 0 0 9.5pt 0;
    font-size: 12.2pt;
    line-height: 1.48;
    color: var(--near-black);
    break-inside: avoid;
  }
  .op-summary p {
    margin: 0 0 4pt 0;
    line-height: 1.48;
  }
  .op-summary p:last-child { margin-bottom: 0; }
  .op-summary-label {
    font-size: 12.4pt;
    font-weight: 500;
    color: var(--brand);
    margin-bottom: 3pt;
  }

  /* 指标卡组（结构并列卡片统一赤橙顶条，焦点大数字用朱红） */
  .metric-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 9pt;
    margin: 0 0 9.5pt 0;
    break-inside: avoid;
  }
  .metric-grid.cols-2 { grid-template-columns: repeat(2, 1fr); }
  .metric-grid.cols-4 { grid-template-columns: repeat(4, 1fr); }
  .metric-card {
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-top: 2.4pt solid var(--accent);
    border-radius: 5pt;
    padding: 7.5pt 10pt 8pt 10pt;
    break-inside: avoid;
  }
  .metric-label {
    font-size: 12pt;
    color: var(--olive);
    line-height: 1.32;
    margin-bottom: 2.5pt;
  }
  .metric-value {
    font-size: 17pt;
    font-weight: 500;
    color: var(--brand);
    line-height: 1.18;
    font-variant-numeric: lining-nums tabular-nums;
  }
  .metric-note {
    font-size: 12pt;
    color: var(--stone);
    line-height: 1.32;
    margin-top: 2.5pt;
  }

  body.mode-onepager h2 {
    font-size: 14pt;
    font-weight: 500;
    line-height: 1.28;
    margin: 10pt 0 6pt 0;
    border-left: 2.8pt solid var(--accent);
    padding-left: 8pt;
    color: var(--near-black);
  }
  body.mode-onepager h3 {
    font-size: 12.8pt;
    margin: 7pt 0 4pt 0;
  }
  body.mode-onepager p {
    margin: 0 0 6pt 0;
    line-height: 1.46;
  }
  body.mode-onepager ul, body.mode-onepager ol {
    margin: 4pt 0 7pt 0;
    padding-left: 18pt;
    line-height: 1.46;
  }
  body.mode-onepager li { margin-bottom: 3pt; }
  body.mode-onepager .consensus-grid {
    column-gap: 9.5pt;
    row-gap: 8pt;
    margin: 0 0 9.5pt 0;
  }
  body.mode-onepager .consensus-card {
    border-top: 2.2pt solid var(--accent);
    padding: 8pt 10.5pt 8.5pt 10.5pt;
  }
  body.mode-onepager .card-title {
    font-size: 12.6pt;
    margin-bottom: 5pt;
    padding-bottom: 4.5pt;
  }
  body.mode-onepager .card-body {
    font-size: 12pt;
    line-height: 1.44;
  }
  body.mode-onepager table.editorial-table,
  body.mode-onepager table.kami-table {
    font-size: 12pt;
    line-height: 1.38;
    margin: 4pt 0 8pt 0;
  }
  body.mode-onepager table.editorial-table th,
  body.mode-onepager table.kami-table th {
    padding: 4.8pt 5.5pt;
  }
  body.mode-onepager table.editorial-table td,
  body.mode-onepager table.kami-table td {
    padding: 4.8pt 5.5pt;
  }
  body.mode-onepager .table-note {
    padding: 6.5pt 10.5pt;
    margin: 5pt 0 8pt 0;
    font-size: 12pt;
    line-height: 1.44;
  }
  body.mode-onepager .callout {
    padding: 8pt 11.5pt;
    margin: 8pt 0;
    font-size: 12pt;
    line-height: 1.46;
  }
  body.mode-onepager .takeaway {
    padding: 8.5pt 12pt;
    margin: 9pt 0 0 0;
    font-size: 12pt;
    line-height: 1.46;
  }
  body.mode-onepager .takeaway-label {
    font-size: 12.8pt;
    margin-bottom: 4pt;
  }
  body.mode-onepager .takeaway p {
    font-size: 12pt;
    line-height: 1.45;
    margin-bottom: 3.5pt;
  }
  body.mode-onepager .takeaway p:last-child { margin-bottom: 0; }
  body.mode-onepager figure.diagram-figure {
    margin: 6pt 0 8pt 0;
  }
"""

    return f"""
{font_face_css}
{page_rules}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}

  :root {{
    --parchment:  #f5f4ed;
    --ivory:      #faf9f5;
    --warm-sand:  #FDF1EA;
    --near-black: #141413;
    --dark-warm:  #3d3d3a;
    --olive:      #504e49;
    --stone:      #6b6a64;
    --brand:      #A63429;
    --accent:     #D4652F;
    --border:     #eadfd4;
    --border-soft:#ede5dc;
    --tag-light:  #FDF1EA;
    --tag-bg:     #F9E2D4;
    --tag-strong: #F2CDB8;
    --serif: {serif_stack};
    --mono:  {mono_stack};
  }}

  html, body {{ background: var(--parchment); }}

  /* 全篇字号硬底线：任何可见文字不得低于 12pt（小四号） */
  body {{
    color: var(--near-black);
    font-family: var(--serif);
    font-size: 13pt;
    line-height: 1.62;
    letter-spacing: 0.1pt;
    widows: 3;
    orphans: 3;
  }}

  /* ========== 多页模式第 1 页：封面 + 无页码目录 + 底部三列信息栏 ========== */
  .front-page {{
    min-height: 264mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding-top: 15mm;
    break-after: page;
  }}
  .front-header {{
    border-left: 4pt solid var(--brand);
    padding-left: 14pt;
    margin-bottom: 18pt;
  }}
  .front-title {{
    font-size: 30pt;
    font-weight: 500;
    color: var(--near-black);
    line-height: 1.28;
    margin-bottom: 10pt;
    letter-spacing: 0.3pt;
  }}
  .front-sub {{
    font-size: 15pt;
    color: var(--olive);
    line-height: 1.5;
  }}

  .front-toc {{
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-top: 2.5pt solid var(--accent);
    border-radius: 6pt;
    padding: 18pt 22pt 20pt 22pt;
    margin: 8pt 0 12pt 0;
  }}
  .front-toc-head {{
    font-size: 18.5pt;
    font-weight: 500;
    color: var(--brand);
    margin-bottom: 12pt;
    padding-bottom: 8pt;
    border-bottom: 1pt solid var(--border);
    letter-spacing: 1pt;
  }}
  .toc-group {{
    padding: 10pt 0;
    border-bottom: 0.6pt dotted var(--border);
  }}
  .toc-group:last-child {{
    border-bottom: none;
    padding-bottom: 2pt;
  }}
  .toc-chapter {{
    font-size: 16pt;
    font-weight: 500;
    color: var(--near-black);
    line-height: 1.4;
    margin-bottom: 6pt;
  }}
  .toc-chapter-num {{ color: var(--brand); }}
  .toc-subs {{ padding-left: 24pt; }}
  .toc-sub {{
    font-size: 14pt;
    font-weight: 400;
    color: var(--olive);
    line-height: 1.65;
  }}
  .toc-sub-dot {{ color: var(--accent); margin-right: 6pt; }}

  .toc-cols {{ display: table; width: 100%; table-layout: fixed; }}
  .toc-col {{ display: table-cell; width: 50%; vertical-align: top; }}
  .toc-col:first-child {{ padding-right: 12pt; border-right: 0.7pt solid var(--border-soft); }}
  .toc-col:last-child {{ padding-left: 14pt; }}
  .front-toc.two-col {{ padding: 18pt 18pt 20pt 18pt; }}
  .front-toc.two-col .toc-group {{ padding: 11pt 0; }}
  .front-toc.two-col .toc-group:first-child {{ padding-top: 2pt; }}
  .front-toc.two-col .toc-chapter {{ font-size: 14.4pt; margin-bottom: 5pt; }}
  .front-toc.two-col .toc-subs {{ padding-left: 14pt; }}
  .front-toc.two-col .toc-sub {{ font-size: 12.1pt; line-height: 1.62; }}
  .front-toc.two-col .toc-sub-dot {{ margin-right: 4pt; }}

  .cover-meta-grid {{
    width: 100%;
    border-collapse: collapse;
    border-top: 1.2pt solid var(--border);
    margin-top: 12pt;
  }}
  .cover-meta-grid td {{
    padding: 12pt 12pt 2pt 0;
    font-size: 12.8pt;
    color: var(--stone);
    border: none;
    vertical-align: top;
    line-height: 1.55;
  }}
  .cover-meta-grid td strong {{
    display: block;
    color: var(--dark-warm);
    font-weight: 500;
    font-size: 13pt;
    margin-bottom: 3pt;
  }}

  /* ========== 正文章节 ========== */
  .chapter {{ break-before: page; }}
  .chapter.chapter-flow {{ break-before: auto; margin-top: 12pt; }}
  .chapter.chapter-flow h1 {{ font-size: 20pt; margin: 0 0 7pt 0; }}
  .chapter.chapter-flow > p {{ font-size: 12.6pt; line-height: 1.54; margin-bottom: 8pt; }}
  .chapter.chapter-flow h2:not(.faq-h2):not(.page-start-h2) {{ font-size: 15pt; margin: 9pt 0 6pt 0; }}
  .chapter.chapter-flow table.editorial-table,
  .chapter.chapter-flow table.kami-table {{ font-size: 12.2pt; line-height: 1.48; margin: 4pt 0 6pt 0; }}
  .chapter.chapter-flow table.editorial-table th,
  .chapter.chapter-flow table.kami-table th {{ padding: 6pt 5pt; }}
  .chapter.chapter-flow table.editorial-table td,
  .chapter.chapter-flow table.kami-table td {{ padding: 6pt 5pt; }}
  .page-break {{ break-before: page; height: 0; }}

  h1 {{
    font-size: 21pt;
    font-weight: 500;
    line-height: 1.26;
    margin: 10pt 0 16pt 0;
    border-left: 3.2pt solid var(--brand);
    border-radius: 1.5pt;
    padding-left: 10pt;
    color: var(--near-black);
    break-after: avoid;
  }}
  h2 {{
    font-size: 16pt;
    font-weight: 500;
    line-height: 1.32;
    margin: 20pt 0 11pt 0;
    color: var(--near-black);
    border-left: 2.6pt solid var(--accent);
    padding-left: 8pt;
    break-after: avoid;
  }}
  h2.page-start-h2 {{ break-before: page; margin: 10pt 0 18pt 0; }}
  h2.consensus-h2 {{ margin: 16pt 0 18pt 0; font-size: 16.5pt; }}
  h2.page-start-h2.consensus-h2 {{ margin: 6pt 0 22pt 0; font-size: 17.5pt; }}
  h2.faq-h2 {{ margin: 16pt 0 16pt 0; font-size: 16.5pt; }}
  h2.page-start-h2.faq-h2 {{ margin: 6pt 0 18pt 0; font-size: 17pt; }}
  h3 {{
    font-size: 14pt;
    font-weight: 500;
    line-height: 1.38;
    margin: 12pt 0 6pt 0;
    color: var(--brand);
    break-after: avoid;
  }}
  p {{ margin: 0 0 11pt 0; line-height: 1.64; color: var(--near-black); }}
  strong {{ font-weight: 500; color: var(--near-black); }}
  em {{ font-style: normal; color: var(--olive); }}
  a {{ color: var(--brand); text-decoration: none; }}
  ul, ol {{ margin: 6pt 0 11pt 0; padding-left: 20pt; line-height: 1.64; }}
  li {{ margin-bottom: 5pt; }}
  ul li::marker {{ color: var(--brand); }}
  ol li::marker {{ color: var(--brand); font-weight: 500; }}
  hr {{ border: none; border-top: 0.8pt solid var(--border); margin: 14pt 0; }}

  code {{
    font-family: var(--mono);
    font-size: 12pt;
    background: var(--ivory);
    padding: 0.5pt 3.5pt;
    border-radius: 2pt;
    color: var(--brand);
  }}
  pre {{
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-left: 2.5pt solid var(--accent);
    border-radius: 4pt;
    padding: 10pt 12pt;
    margin: 8pt 0 12pt 0;
    font-family: var(--mono);
    font-size: 12pt;
    line-height: 1.5;
    white-space: pre-wrap;
    word-break: break-word;
    break-inside: avoid;
  }}
  pre code {{ background: none; padding: 0; color: var(--dark-warm); }}

  /* ========== 2×2 等大暖象牙并列卡片（同级同色，自适应等高） ========== */
  .consensus-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    {consensus_grid_rows}
    column-gap: 14pt;
    row-gap: 18pt;
    margin: 0 0 24pt 0;
  }}
  .consensus-card {{
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-top: 2.5pt solid var(--accent);
    border-radius: 6pt;
    padding: 15pt 14pt 14pt 14pt;
    {consensus_card_height_css}
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    break-inside: avoid;
  }}
  .card-title {{
    font-size: 13.4pt;
    font-weight: 500;
    color: var(--near-black);
    margin-bottom: 10pt;
    padding-bottom: 7pt;
    border-bottom: 0.6pt solid var(--border-soft);
    line-height: 1.38;
  }}
  .card-num {{
    display: inline-block;
    background: var(--tag-bg);
    color: var(--brand);
    font-family: var(--mono);
    font-size: 12pt;
    font-weight: 500;
    padding: 0.5pt 5pt;
    border-radius: 3pt;
    margin-right: 6pt;
    font-variant-numeric: lining-nums tabular-nums;
  }}
  .card-body {{
    font-size: 13.4pt;
    color: var(--dark-warm);
    line-height: 1.72;
  }}

  /* ========== 表格（全篇 >= 12pt，配合 <colgroup> 控列宽） ========== */
  table.editorial-table,
  table.kami-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.4pt;
    line-height: 1.54;
    margin: 8pt 0 14pt 0;
    table-layout: fixed;
    word-wrap: break-word;
    overflow-wrap: break-word;
    break-inside: auto;
  }}
  table.editorial-table thead,
  table.kami-table thead {{ display: table-header-group; }}
  table.editorial-table tr,
  table.kami-table tr {{ break-inside: avoid; }}
  table.editorial-table th,
  table.kami-table th {{
    text-align: left;
    font-weight: 500;
    color: var(--dark-warm);
    padding: 8pt 5.5pt;
    border-bottom: 1.4pt solid var(--brand);
    background: var(--warm-sand);
    vertical-align: top;
  }}
  table.editorial-table td,
  table.kami-table td {{
    padding: 8.5pt 5.5pt;
    border-bottom: 0.6pt solid var(--border-soft);
    vertical-align: top;
    color: var(--near-black);
  }}
  table.editorial-table.striped tbody tr:nth-child(even) td,
  table.kami-table.striped tbody tr:nth-child(even) td {{ background: var(--ivory); }}

  .table-note {{
    background: var(--ivory);
    border: 0.7pt solid var(--border);
    border-left: 3pt solid var(--accent);
    border-radius: 4pt;
    padding: 10pt 14pt;
    margin: 12pt 0 10pt 0;
    font-size: 12.6pt;
    line-height: 1.62;
    color: var(--olive);
    break-inside: avoid;
  }}

  /* ========== 朱红-赤橙三阶实色徽章与文本标签（禁 rgba） ========== */
  .badge-p0 {{
    display: inline-block;
    background: #A63429;
    color: #faf9f5;
    font-family: var(--mono);
    font-size: 12pt;
    font-weight: 500;
    padding: 1pt 5pt;
    border-radius: 3pt;
  }}
  .badge-p1 {{
    display: inline-block;
    background: #D4652F;
    color: #faf9f5;
    font-family: var(--mono);
    font-size: 12pt;
    font-weight: 500;
    padding: 1pt 5pt;
    border-radius: 3pt;
  }}
  .badge-p2 {{
    display: inline-block;
    background: #F9E2D4;
    color: #A63429;
    font-family: var(--mono);
    font-size: 12pt;
    font-weight: 500;
    padding: 1pt 5pt;
    border-radius: 3pt;
  }}
  .tag {{
    display: inline-block;
    background: var(--tag-bg);
    color: var(--brand);
    font-size: 12pt;
    font-weight: 500;
    padding: 0.5pt 5pt;
    border-radius: 3pt;
    margin-right: 4pt;
  }}
  .sym-ok {{ color: var(--brand); font-weight: 500; }}
  .sym-no {{ color: var(--stone); font-weight: 500; }}
  .accent-num {{ color: var(--brand); font-weight: 500; }}

  /* ========== 提示框 / 卡片式 FAQ / 收尾行动卡片 ========== */
  .callout {{
    background: var(--ivory);
    border: 0.7pt solid var(--border);
    border-left: 3pt solid var(--accent);
    padding: 12pt 16pt;
    border-radius: 5pt;
    margin: 14pt 0;
    font-size: 12.6pt;
    line-height: 1.62;
    break-inside: avoid;
  }}
  .callout-label {{
    font-size: 13pt;
    font-weight: 500;
    color: var(--accent);
    margin-bottom: 5pt;
  }}
  .callout p:last-child {{ margin-bottom: 0; }}

  figure.diagram-figure + .callout {{
    padding: 8.5pt 13pt;
    margin: 8pt 0 10pt 0;
    font-size: 12.2pt;
    line-height: 1.5;
  }}
  .consensus-grid + .callout {{
    margin: 20pt 0 12pt 0;
    padding: 14pt 17pt;
    font-size: 13pt;
    line-height: 1.68;
  }}

  .faq-card {{
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-left: 3pt solid var(--accent);
    border-radius: 6pt;
    padding: 14pt 16pt;
    margin: 0 0 14pt 0;
    break-inside: avoid;
  }}
  .faq-q {{
    margin: 0 0 7pt 0;
    font-size: 14.2pt;
    font-weight: 500;
    color: var(--brand);
    line-height: 1.4;
    break-after: avoid;
  }}
  .faq-a {{
    font-size: 13pt;
    color: var(--near-black);
    line-height: 1.68;
  }}

  .takeaway {{
    background: var(--ivory);
    border: 0.8pt solid var(--border);
    border-left: 3.5pt solid var(--brand);
    border-top: 2pt solid var(--tag-strong);
    border-radius: 6pt;
    padding: 14pt 17pt;
    margin: 18pt 0 8pt 0;
    font-size: 13pt;
    line-height: 1.68;
    break-inside: avoid;
  }}
  .takeaway-label {{
    font-size: 14.2pt;
    font-weight: 500;
    color: var(--brand);
    margin-bottom: 8pt;
  }}
  .takeaway p {{ margin-bottom: 6pt; font-size: 13pt; line-height: 1.68; }}
  .takeaway p:last-child {{ margin-bottom: 0; }}

  /* ========== 截图与真点比例矢量图（viewBox="0 0 516 H"） ========== */
  figure.diagram-figure {{
    margin: 10pt 0 14pt 0;
    break-inside: avoid;
    text-align: center;
  }}
  figure.diagram-figure svg {{
    width: 100%;
    height: auto;
    display: block;
  }}
  figure.shot {{
    margin: 10pt 0 12pt 0;
    break-inside: avoid;
    text-align: center;
  }}
  figure.shot img {{
    width: auto;
    max-width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
    border: 1pt solid var(--border);
    border-radius: 4pt;
  }}
  figure.shot figcaption {{
    font-size: 12pt;
    color: var(--stone);
    margin-top: 5pt;
    line-height: 1.45;
  }}
{onepager_overrides if mode == "onepager" else ""}
{extra_css}
"""


_OPEN_BRACKETS = "（([【「『《{"
_CLOSE_BRACKETS = "）)]】」』》}"
_BRACKET_SKIP_TAGS = {"style", "script", "code", "pre", "sup", "title"}
_BRACKET_BLOCK_TAGS = {
    "p", "div", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
    "header", "footer", "section", "article", "blockquote", "tr", "br",
    "hr", "figcaption", "text", "tspan", "body", "html",
}
_NO_SPACE_AFTER_CLOSE = set(_CLOSE_BRACKETS + "，。、；：？！,.!?;:·—–-…/｜|")
_NO_SPACE_BEFORE_OPEN = set(_OPEN_BRACKETS)
_BRACKET_URL_RE = re.compile(r"https?://[^\s<>\"']+")
_BRACKET_OPEN_RE = re.compile(rf"([^\s{re.escape(_OPEN_BRACKETS)}])([{re.escape(_OPEN_BRACKETS)}])")
_BRACKET_CLOSE_RE = re.compile(
    rf"([{re.escape(_CLOSE_BRACKETS)}])([^\s{re.escape(_CLOSE_BRACKETS)}，。、；：？！,.!?;:·—–\-…/｜|])"
)


def ensure_space_around_brackets(text: str) -> str:
    """Ensure every opening/closing bracket has clean exterior spacing without corrupting URLs."""
    slots: dict[str, str] = {}

    def _mask(m: re.Match) -> str:
        k = f"\x00URL{len(slots)}\x00"
        slots[k] = m.group(0)
        return k

    s = _BRACKET_URL_RE.sub(_mask, str(text))
    s = _BRACKET_OPEN_RE.sub(r"\1 \2", s)
    s = _BRACKET_CLOSE_RE.sub(r"\1 \2", s)
    for k, v in slots.items():
        s = s.replace(k, v)
    return s


def normalize_bracket_spacing_html(html_doc: str) -> str:
    """Normalize exterior spacing around all bracket types in visible HTML/SVG text nodes."""
    tokens = re.split(r"(<!--.*?-->|<[^>]+>)", html_doc, flags=re.DOTALL)
    skip_stack: list[str] = []
    prev_vis_char = ""
    prev_text_idx: int | None = None
    last_was_close_inline = False

    for i, tok in enumerate(tokens):
        if not tok or tok.startswith("<!--"):
            continue
        if tok.startswith("<"):
            m = re.match(r"^<\s*(/)?\s*([A-Za-z0-9:_-]+)", tok)
            if m:
                is_end = bool(m.group(1))
                tag = m.group(2).lower()
                is_self = tok.rstrip().endswith("/>")
                if tag in _BRACKET_SKIP_TAGS and not is_self:
                    if is_end:
                        if skip_stack and skip_stack[-1] == tag:
                            skip_stack.pop()
                        if tag == "code" and not skip_stack:
                            prev_vis_char = "X"
                            prev_text_idx = None
                            last_was_close_inline = True
                            continue
                    else:
                        skip_stack.append(tag)
                    prev_vis_char = ""
                    prev_text_idx = None
                    last_was_close_inline = False
                elif tag in _BRACKET_BLOCK_TAGS:
                    prev_vis_char = ""
                    prev_text_idx = None
                    last_was_close_inline = False
                else:
                    last_was_close_inline = is_end
            continue

        if skip_stack:
            continue

        fixed = ensure_space_around_brackets(tok)
        if fixed and prev_vis_char and not fixed[0].isspace():
            if fixed[0] in _OPEN_BRACKETS and prev_vis_char not in _NO_SPACE_BEFORE_OPEN and not prev_vis_char.isspace():
                if last_was_close_inline or prev_text_idx is None:
                    fixed = " " + fixed
                else:
                    tokens[prev_text_idx] += " "
            elif prev_vis_char in _CLOSE_BRACKETS and fixed[0] not in _NO_SPACE_AFTER_CLOSE:
                fixed = " " + fixed

        tokens[i] = fixed
        if fixed:
            prev_vis_char = fixed[-1]
            prev_text_idx = i
            last_was_close_inline = False

    return "".join(tokens)


def clean_editorial_symbols(text: str) -> str:
    replacements = [
        ("⚠️ **", "<span class='tag'>注意</span> **"),
        ("⚠️ ", "<span class='tag'>注意</span> "),
        ("⚠️", "<span class='tag'>注意</span>"),
        ("⭐ **", "<span class='tag'>重点</span> **"),
        ("⭐ ", "<span class='tag'>重点</span> "),
        ("⭐", "<span class='tag'>重点</span>"),
        ("✅ ", "<span class='sym-ok'>✓</span> "),
        ("✅", "<span class='sym-ok'>✓</span>"),
        ("❌ ", "<span class='sym-no'>✕</span> "),
        ("❌", "<span class='sym-no'>✕</span>"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def fix_cjk_bold_pre(md_text: str) -> str:
    """Convert **bold** outside code spans/blocks so CJK punctuation never breaks CommonMark."""
    slots: dict[str, str] = {}

    def _mask(m: re.Match) -> str:
        k = f"CODESLOT{len(slots)}X"
        slots[k] = m.group(0)
        return k

    masked = re.sub(r"```.*?```", _mask, md_text, flags=re.DOTALL)
    masked = re.sub(r"`[^`\n]+`", _mask, masked)
    masked = re.sub(
        r"\*\*((?:(?!\*\*).)+?)\*\*",
        lambda m: f"<strong>{m.group(1)}</strong>",
        masked,
    )
    for k, v in slots.items():
        masked = masked.replace(k, v)
    return masked


def strip_frontmatter(md_text: str) -> str:
    if md_text.startswith("---\n"):
        end_fm = md_text.find("\n---\n", 4)
        if end_fm != -1:
            return md_text[end_fm + 5 :].lstrip()
    return md_text


def split_markdown_chapters(md_text: str) -> tuple[str, list[str], list[dict]]:
    """Extract H1 title, top blockquote lines, and ## chapters for report mode."""
    md_text = strip_frontmatter(md_text)
    lines = md_text.splitlines()
    h1_title = ""
    top_meta_lines: list[str] = []
    start_idx = 0
    for i, ln in enumerate(lines):
        if ln.startswith("# ") and not h1_title:
            h1_title = ln[2:].strip()
        elif ln.startswith("> ") and start_idx == 0:
            top_meta_lines.append(ln[2:].strip())
        elif ln.startswith("## "):
            start_idx = i
            break

    body_md = "\n".join(lines[start_idx:]) if start_idx else md_text
    blocks = re.split(r"(?m)^(?=## )", body_md)
    chapters = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if block.startswith("## "):
            first, *rest = block.splitlines()
            chapters.append({"title": first[3:].strip(), "md": "\n".join(rest).strip()})
        else:
            chapters.append({"title": h1_title or "正文", "md": block})
    return h1_title, top_meta_lines, chapters


def split_onepager_source(md_text: str) -> tuple[str, list[str], str]:
    """Extract H1 title, optional top summary blockquote, and body Markdown for onepager mode."""
    md_text = strip_frontmatter(md_text)
    lines = md_text.splitlines()
    h1_title = ""
    summary_lines: list[str] = []
    body_start = 0

    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("# ") and not h1_title:
            h1_title = stripped[2:].strip()
            i += 1
            break
        break

    while i < len(lines) and not lines[i].strip():
        i += 1

    # Collect contiguous top blockquote (unless it is a GitHub [!ALERT] callout)
    if i < len(lines) and lines[i].lstrip().startswith(">") and not re.match(
        r"^>\s*\[!(IMPORTANT|TIP|NOTE|WARNING)\]", lines[i].lstrip()
    ):
        while i < len(lines) and lines[i].lstrip().startswith(">"):
            summary_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
            i += 1

    body_start = i
    body_md = "\n".join(lines[body_start:]).strip()
    return h1_title, summary_lines, body_md


def render_markdown_fragment(
    md_fragment: str,
    md_dir: Path,
    svg_dir: Path | None,
    svg_counter: list[int],
    page_start_h2: set[str],
    alert_labels: dict[str, str],
    shift_headings: bool = True,
) -> str:
    md_fragment = clean_editorial_symbols(md_fragment)
    md_fragment = fix_cjk_bold_pre(md_fragment)

    md_fragment = re.sub(
        r"<!--\s*pagebreak\s*-->",
        '\n\n<div class="page-break"></div>\n\n',
        md_fragment,
    )

    md_engine = MarkdownIt("gfm-like", {"html": True, "breaks": False, "linkify": False}).enable("table")

    svg_slots: dict[str, str] = {}

    def _replace_named_svg(m: re.Match) -> str:
        fname = m.group(1).strip()
        cand = (svg_dir / fname) if svg_dir else (md_dir / fname)
        if cand.exists():
            token = f"SVGSLOT{len(svg_slots)}X"
            svg_slots[token] = f'<figure class="diagram-figure">{cand.read_text(encoding="utf-8")}</figure>'
            return f"\n\n{token}\n\n"
        return m.group(0)

    md_fragment = re.sub(r"```svg:([^\n]+)\n.*?```", _replace_named_svg, md_fragment, flags=re.DOTALL)

    def _replace_mermaid(m: re.Match) -> str:
        svg_counter[0] += 1
        idx = svg_counter[0]
        if svg_dir:
            cand = svg_dir / f"figure_{idx}.svg"
            if cand.exists():
                token = f"SVGSLOT{len(svg_slots)}X"
                svg_slots[token] = f'<figure class="diagram-figure">{cand.read_text(encoding="utf-8")}</figure>'
                return f"\n\n{token}\n\n"
        return m.group(0)

    md_fragment = re.sub(r"```mermaid\n(.*?)```", _replace_mermaid, md_fragment, flags=re.DOTALL)

    alert_slots: dict[str, str] = {}

    def _replace_alert(m: re.Match) -> str:
        kind = m.group(1)
        inner_lines = [re.sub(r"^>\s?", "", ln) for ln in m.group(2).splitlines()]
        inner_html = md_engine.render("\n".join(inner_lines).strip())
        label = alert_labels.get(kind, kind)
        token = f"ALERTSLOT{len(alert_slots)}X"
        alert_slots[token] = (
            f'<div class="callout"><div class="callout-label">{html.escape(label)}</div>{inner_html}</div>'
        )
        return f"\n\n{token}\n\n"

    md_fragment = re.sub(
        r"(?m)^>\s*\[!(IMPORTANT|TIP|NOTE|WARNING)\]\s*\n((?:>.*\n?)+)",
        _replace_alert,
        md_fragment,
    )

    out_html = md_engine.render(md_fragment)

    for mapping in (svg_slots, alert_slots):
        for token, repl in mapping.items():
            out_html = out_html.replace(f"<p>{token}</p>", repl).replace(token, repl)

    def _upgrade_img(m: re.Match) -> str:
        src = m.group(1)
        alt = m.group(2)
        p = Path(src)
        if not p.is_absolute():
            p = (md_dir / src).resolve()
        src_uri = p.as_uri() if p.exists() else src
        cap = f"<figcaption>{alt}</figcaption>" if alt else ""
        return f'<figure class="shot"><img src="{src_uri}" alt="{alt}">{cap}</figure>'

    out_html = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)"(?:\s*/)?></p>', _upgrade_img, out_html)

    if shift_headings:
        # In report mode, ## became chapter h1, so ### -> h2 and #### -> h3
        out_html = re.sub(r"<h4>(.*?)</h4>", r"<h3>\1</h3>", out_html, flags=re.DOTALL)

        def _style_h3(m: re.Match) -> str:
            inner = m.group(1).strip()
            plain = re.sub(r"<[^>]+>", "", inner).strip()
            classes = []
            if plain in page_start_h2:
                classes.append("page-start-h2")
            if "共识" in plain:
                classes.append("consensus-h2")
            if any(k in plain for k in ("常见关切", "常见问题", "常见疑问", "FAQ", "答疑")):
                classes.append("faq-h2")
            cls_attr = f' class="{" ".join(classes)}"' if classes else ""
            return f"<h2{cls_attr}>{inner}</h2>"

        out_html = re.sub(r"<h3>(.*?)</h3>", _style_h3, out_html, flags=re.DOTALL)

        def _ensure_h2_class(tag_open: str, cls: str) -> str:
            if 'class="' in tag_open:
                if cls in tag_open:
                    return tag_open
                return tag_open.replace('class="', f'class="{cls} ', 1)
            return tag_open.replace("<h2", f'<h2 class="{cls}"', 1)

        out_html = re.sub(
            r'(<h2\b[^>]*>)(.*?</h2>\s*<div class="consensus-grid">)',
            lambda m: _ensure_h2_class(m.group(1), "consensus-h2") + m.group(2),
            out_html,
            flags=re.DOTALL,
        )
        out_html = re.sub(
            r'(<h2\b[^>]*>)(.*?</h2>\s*<div class="faq-card">)',
            lambda m: _ensure_h2_class(m.group(1), "faq-h2") + m.group(2),
            out_html,
            flags=re.DOTALL,
        )

    def _enhance_table(m: re.Match) -> str:
        tbl = m.group(0)
        tbl = re.sub(r"<strong>P0</strong>", '<span class="badge-p0">P0</span>', tbl)
        tbl = re.sub(r"<strong>P1</strong>", '<span class="badge-p1">P1</span>', tbl)
        tbl = re.sub(r"<strong>P2</strong>", '<span class="badge-p2">P2</span>', tbl)
        if 'class="' in tbl.split(">", 1)[0]:
            return tbl
        return tbl.replace("<table>", '<table class="editorial-table striped">', 1)

    out_html = re.sub(r"<table\b[^>]*>.*?</table>", _enhance_table, out_html, flags=re.DOTALL)
    return out_html


def stamp_metadata(pdf_path: Path, title: str, author: str, subject: str, keywords: str) -> None:
    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    meta = {
        "/Title": title,
        "/Subject": subject,
        "/Keywords": keywords,
        "/Creator": "Red Editorial PDF Renderer",
    }
    if author:
        meta["/Author"] = author
    writer.add_metadata(meta)
    tmp_path = pdf_path.with_suffix(".meta.tmp.pdf")
    with tmp_path.open("wb") as f:
        writer.write(f)
    tmp_path.replace(pdf_path)


def assemble_document(md_path: Path, cfg: dict, mode: str) -> str:
    md_text = md_path.read_text(encoding="utf-8")
    fonts_dir = Path(cfg["fonts_dir"]).expanduser() if cfg.get("fonts_dir") else None
    font_face_css, serif_loaded, mono_loaded = discover_fonts(fonts_dir)
    serif_stack, mono_stack = build_font_stacks(serif_loaded, mono_loaded)

    svg_dir = Path(cfg["svg_dir"]).expanduser() if cfg.get("svg_dir") else None
    consensus_card_height = cfg.get("consensus_card_height") or "auto"
    show_footer = bool(cfg.get("show_footer", False))
    page_margin = cfg.get("page_margin")
    extra_css = cfg.get("extra_css") or ""
    alert_labels = {
        "IMPORTANT": "核心要点提醒",
        "TIP": "协作推进建议",
        "NOTE": "补充说明",
        "WARNING": "风险提示",
        **(cfg.get("alert_labels") or {}),
    }

    author = cfg.get("author") or ""
    doc_date = cfg.get("date") or date.today().isoformat()
    svg_counter = [0]

    if mode == "onepager":
        h1_title, summary_lines, body_md = split_onepager_source(md_text)
        title = cfg.get("title") or h1_title or md_path.stem
        running_title = cfg.get("running_title") or title
        subtitle = cfg.get("subtitle") or ""
        description = cfg.get("description") or subtitle[:150]
        keywords = cfg.get("keywords") or "一页纸总结, 刊物版PDF"

        css = build_css(
            mode="onepager",
            running_title=running_title,
            font_face_css=font_face_css,
            serif_stack=serif_stack,
            mono_stack=mono_stack,
            consensus_card_height=consensus_card_height,
            show_footer=show_footer,
            page_margin=page_margin,
            extra_css=extra_css,
        )

        meta_items: list[str] = cfg.get("meta_items") or []
        if not meta_items:
            if author:
                meta_items.append(f"整理：{author}")
            if cfg.get("date"):
                meta_items.append(f"日期：{cfg['date']}")

        meta_html = ""
        if meta_items:
            joined = '<span class="op-meta-sep">｜</span>'.join(html.escape(m) for m in meta_items)
            meta_html = f'<div class="op-meta-row">{joined}</div>'

        subtitle_html = f'<div class="op-subtitle">{html.escape(subtitle)}</div>' if subtitle else ""

        summary_html = ""
        if summary_lines:
            md_engine = MarkdownIt("gfm-like", {"html": True, "breaks": False, "linkify": False})
            raw_sum = fix_cjk_bold_pre(clean_editorial_symbols("\n".join(summary_lines).strip()))
            inner_sum = md_engine.render(raw_sum)
            sum_label = cfg.get("summary_label") or ""
            label_html = f'<div class="op-summary-label">{html.escape(sum_label)}</div>' if sum_label else ""
            summary_html = f'<div class="op-summary">{label_html}{inner_sum}</div>'

        body_html = render_markdown_fragment(
            body_md,
            md_path.parent,
            svg_dir,
            svg_counter,
            page_start_h2=set(),
            alert_labels=alert_labels,
            shift_headings=False,
        )

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{html.escape(title)}</title>
<meta name="author" content="{html.escape(author)}">
<meta name="description" content="{html.escape(description)}">
<meta name="keywords" content="{html.escape(keywords)}">
<style>
{css}
</style>
</head>
<body class="mode-onepager">
  <header class="op-header">
    <div class="op-title">{html.escape(title)}</div>
    {subtitle_html}
    {meta_html}
  </header>
  {summary_html}
  <main class="op-body">
    {body_html}
  </main>
</body>
</html>
"""

    # Multi-page editorial report mode
    h1_title, top_meta_lines, chapters = split_markdown_chapters(md_text)
    title = cfg.get("title") or h1_title or md_path.stem
    running_title = cfg.get("running_title") or title
    subtitle = cfg.get("subtitle") or " ".join(top_meta_lines[:1])
    cover_title_html = cfg.get("cover_title_html") or html.escape(title).replace(" · ", "<br>")
    description = cfg.get("description") or subtitle[:150]
    keywords = cfg.get("keywords") or "汇报材料, 行动方案, 刊物版PDF"

    default_meta_author = f"{html.escape(author)}<br>{html.escape(doc_date)}" if author else html.escape(doc_date)
    cover_meta = cfg.get("cover_meta") or [
        ("适用范围", "团队内部同步与评审参阅"),
        ("文档定位", "核心共识与分阶段行动方案"),
        ("版本与日期", default_meta_author),
    ]
    flow_chapters = set(cfg.get("flow_chapters") or [])
    page_start_h2 = set(cfg.get("page_start_h2") or [])

    css = build_css(
        mode="report",
        running_title=running_title,
        font_face_css=font_face_css,
        serif_stack=serif_stack,
        mono_stack=mono_stack,
        consensus_card_height=consensus_card_height,
        show_footer=True,
        page_margin=page_margin,
        extra_css=extra_css,
    )

    toc_groups: list[str] = []
    chapters_html: list[str] = []

    for idx, ch in enumerate(chapters, 1):
        cn_num = CN_NUMS[idx - 1] if idx <= len(CN_NUMS) else str(idx)
        ch_title = re.sub(r"^[一二三四五六七八九十]+、\s*", "", ch["title"]).strip()
        full_ch_title = f"{cn_num}、{ch_title}"

        sub_items = []
        for st in re.findall(r"(?m)^### (.+)$", ch["md"]):
            clean_st = re.sub(r"[`*]", "", st).strip()
            sub_items.append(
                f'<div class="toc-sub"><span class="toc-sub-dot">·</span>{html.escape(clean_st)}</div>'
            )

        toc_groups.append(
            f'<div class="toc-group">\n'
            f'  <div class="toc-chapter"><span class="toc-chapter-num">{cn_num}、</span>{html.escape(ch_title)}</div>\n'
            f'  <div class="toc-subs">{"".join(sub_items)}</div>\n'
            f'</div>'
        )

        body_html = render_markdown_fragment(
            ch["md"],
            md_path.parent,
            svg_dir,
            svg_counter,
            page_start_h2=page_start_h2,
            alert_labels=alert_labels,
            shift_headings=True,
        )

        ch_cls = "chapter chapter-flow" if idx in flow_chapters else "chapter"
        chapters_html.append(
            f'<section class="{ch_cls}" id="chapter-{idx:02d}">\n'
            f'  <h1>{html.escape(full_ch_title)}</h1>\n'
            f'  {body_html}\n'
            f'</section>'
        )

    toc_columns = int(cfg.get("toc_columns") or (2 if len(toc_groups) >= 6 else 1))
    if toc_columns == 2 and len(toc_groups) >= 2:
        mid = (len(toc_groups) + 1) // 2
        left_toc = "".join(toc_groups[:mid])
        right_toc = "".join(toc_groups[mid:])
        toc_inner_html = (
            f'<div class="toc-cols">'
            f'<div class="toc-col">{left_toc}</div>'
            f'<div class="toc-col">{right_toc}</div>'
            f'</div>'
        )
        toc_cls = "front-toc two-col"
    else:
        toc_inner_html = "".join(toc_groups)
        toc_cls = "front-toc"

    meta_tds = "".join(f"<td><strong>{html.escape(k)}</strong>{v}</td>" for k, v in cover_meta)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{html.escape(title)}</title>
<meta name="author" content="{html.escape(author)}">
<meta name="description" content="{html.escape(description)}">
<meta name="keywords" content="{html.escape(keywords)}">
<style>
{css}
</style>
</head>
<body class="mode-report">

<section class="front-page">
  <div class="front-header">
    <div class="front-title">{cover_title_html}</div>
    <div class="front-sub">{html.escape(subtitle)}</div>
  </div>

  <div class="{toc_cls}">
    <div class="front-toc-head">目　录</div>
    {toc_inner_html}
  </div>

  <table class="cover-meta-grid">
    <tr>{meta_tds}</tr>
  </table>
</section>

{"".join(chapters_html)}

</body>
</html>
"""


def audit_pdf(
    pdf_path: Path,
    mode: str,
    preview_dir: Path | None,
    png_out: Path | None,
    png_dpi: int,
    min_font_pt: float,
    strict_font: bool,
    strict_onepage: bool,
    expect_tail: str | None,
) -> bool:
    if preview_dir:
        if preview_dir.exists():
            shutil.rmtree(preview_dir)
        preview_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(str(pdf_path))
    fonts_used: set[str] = set()
    min_sz_global = 999.0
    smallest_span = ("", 999.0, 0)
    below_floor: list[tuple[int, float, str]] = []
    passed = True

    print(f"BUILT: {pdf_path.name} | {len(doc)} pages | {pdf_path.stat().st_size / 1024:.0f} KB")

    if png_out and len(doc) >= 1:
        png_out.parent.mkdir(parents=True, exist_ok=True)
        doc[0].get_pixmap(dpi=png_dpi).save(str(png_out))
        print(f"EXPORTED PNG ({png_dpi} DPI): {png_out} ({png_out.stat().st_size / 1024:.0f} KB)")

    for i, page in enumerate(doc):
        if preview_dir:
            page.get_pixmap(dpi=150).save(str(preview_dir / f"page_{i + 1:02d}.png"))
        for f in page.get_fonts():
            if len(f) > 3 and f[3]:
                fonts_used.add(f[3])

        blocks = [b for b in page.get_text("blocks") if (i == 0 or (b[1] > 30 and b[3] < 795))]
        min_y = min((b[1] for b in blocks), default=841.9)
        max_y = max((b[3] for b in blocks), default=0.0)
        for dr in page.get_drawings():
            r = dr["rect"]
            if r.width < 580 and r.height < 760 and r.y0 > 5 and r.y1 < 835:
                if i == 0 or (r.y0 > 30 and r.y1 < 795):
                    if r.y0 < min_y:
                        min_y = r.y0
                    if r.y1 > max_y:
                        max_y = r.y1

        page_h = page.rect.height
        is_single_page = len(doc) == 1
        top_margin = min_y if min_y < page_h else 0.0
        if is_single_page:
            bottom_gap = max(0.0, page_h - max_y)
            fill = (
                (max_y - top_margin) / max(1.0, page_h - 2 * top_margin) * 100.0
                if max_y > top_margin
                else 0.0
            )
        else:
            bottom_gap = max(0.0, 792.0 - max_y) if i > 0 else max(0.0, page_h - max_y)
            fill = (max_y - 42.5) / (792.0 - 42.5) * 100.0 if max_y > 42.5 else 0.0

        d = page.get_text("dict")
        pmin = 999.0
        for blk in d["blocks"]:
            for ln in blk.get("lines", []):
                for sp in ln.get("spans", []):
                    txt = sp["text"].strip()
                    if not txt:
                        continue
                    sz = sp["size"]
                    if sz < pmin:
                        pmin = sz
                    if sz < min_sz_global:
                        min_sz_global = sz
                        smallest_span = (txt[:28], sz, i + 1)
                    if sz < (min_font_pt - 0.05):
                        below_floor.append((i + 1, sz, txt[:28]))

        status = ""
        is_last = i == len(doc) - 1
        if is_single_page:
            asym = bottom_gap - top_margin
            if abs(asym) > 8.0:
                status = (
                    f"  [WARN: 上下留白不对称 top={top_margin:.1f}pt vs bot={bottom_gap:.1f}pt "
                    f"(差{asym:+.1f}pt) — 调整页边距或上半区模块间距]"
                )
        elif i > 0 and not is_last and (fill < 88 or bottom_gap > 55):
            status = (
                f"  [WARN: 上挤下空 fill={fill:.1f}% (top={top_margin:.1f}pt, 底余白={bottom_gap:.0f}pt) "
                f"— 放宽页顶与上半区模块间距]"
            )
        elif i > 0 and is_last and fill < 75:
            status = f"  [INFO: 末页 fill={fill:.1f}% (底余白={bottom_gap:.0f}pt)]"
        elif i > 0 and bottom_gap < 5:
            status = f"  [WARN: bottom gap {bottom_gap:.0f}pt — very close to footer]"
        print(
            f"  Page {i + 1:02d}: top={top_margin:.1f}pt | bottom={max_y:.1f}pt "
            f"(gap={bottom_gap:.0f}pt, ~{fill:.1f}% fill) | min font={pmin:.2f}pt{status}"
        )

    if mode == "onepager" and len(doc) != 1:
        print(f"ONE-PAGER VIOLATION: expected strictly 1 page, got {len(doc)} pages.")
        if strict_onepage:
            passed = False

    if expect_tail:
        page1_text = doc[0].get_text("text") if len(doc) >= 1 else ""
        norm_page = re.sub(r"\s+", "", page1_text)
        norm_tail = re.sub(r"\s+", "", expect_tail)
        if norm_tail not in norm_page:
            print(f"TAIL TEXT VIOLATION: expected snippet {expect_tail!r} not found on Page 1.")
            passed = False
        else:
            print(f"TAIL TEXT CHECK: PASS ({expect_tail!r} present on Page 1)")

    doc.close()
    print(f"EMBEDDED FONTS: {', '.join(sorted(fonts_used))}")
    print(f"GLOBAL MIN FONT SIZE: {min_sz_global:.2f}pt (sample: {smallest_span})")

    if below_floor:
        print(f"FONT FLOOR VIOLATIONS (< {min_font_pt:.2f}pt): {len(below_floor)} spans")
        for pg, sz, sample in below_floor[:8]:
            print(f"  - Page {pg:02d}: {sz:.2f}pt | {sample!r}")
        if strict_font:
            passed = False
    return passed


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Render Warm Parchment & Vermilion-Orange Editorial A4 PDF (One-Pager & Report)"
    )
    ap.add_argument("--input", required=True, help="Source Markdown file")
    ap.add_argument("--output", required=True, help="Output PDF path")
    ap.add_argument(
        "--mode",
        choices=("report", "onepager"),
        default=None,
        help="Layout mode: 'onepager' (strict 1-page summary) or 'report' (multi-page with cover & TOC)",
    )
    ap.add_argument("--config", help="Optional JSON config file")
    ap.add_argument("--title", help="Document title")
    ap.add_argument("--running-title", help="Short title for bottom page footer")
    ap.add_argument("--subtitle", help="Subtitle")
    ap.add_argument("--cover-title-html", help="Custom HTML for report cover title")
    ap.add_argument("--author", help="Optional author name (empty by default)")
    ap.add_argument("--date", help="Document date (YYYY-MM-DD)")
    ap.add_argument("--fonts-dir", help="Optional directory containing local TTF/OTF/WOFF2 fonts")
    ap.add_argument("--svg-dir", help="Directory containing figure_1.svg, figure_2.svg, ...")
    ap.add_argument("--html-out", help="Optional path to save intermediate HTML")
    ap.add_argument("--preview-dir", help="Optional directory to write 150 DPI page PNG previews")
    ap.add_argument("--export-png", action="store_true", help="Export Page 1 high-DPI PNG alongside PDF")
    ap.add_argument("--png-out", help="Explicit output path for Page 1 high-DPI PNG")
    ap.add_argument("--png-dpi", type=int, default=200, help="DPI for --export-png / --png-out (default: 200)")
    ap.add_argument("--min-font-pt", type=float, default=12.0, help="Minimum font size floor in pt (default: 12.0)")
    ap.add_argument("--strict-font", action="store_true", help="Exit non-zero if any span < min-font-pt")
    ap.add_argument("--strict-onepage", action="store_true", help="Exit non-zero if onepager mode exceeds 1 page")
    ap.add_argument("--expect-tail", help="Assert this final snippet appears intact on Page 1")
    ap.add_argument("--refresh-ctime", action="store_true", help="Remove existing output file before rewriting")
    args = ap.parse_args()

    cfg: dict = {}
    if args.config:
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))

    for key in ("title", "running_title", "subtitle", "cover_title_html", "author", "date", "fonts_dir", "svg_dir"):
        val = getattr(args, key)
        if val:
            cfg[key] = val

    mode = args.mode or cfg.get("mode") or "report"
    md_path = Path(args.input).resolve()
    out_pdf = Path(args.output).resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    html_str = normalize_bracket_spacing_html(assemble_document(md_path, cfg, mode=mode))

    body_no_code = re.sub(r"<(pre|code)\b[^>]*>.*?</\1>", "", html_str.split("<body>", 1)[-1], flags=re.DOTALL)
    # Handle <body class="...">
    if "<body" in html_str:
        after_body = re.split(r"<body[^>]*>", html_str, maxsplit=1)[1]
        body_no_code = re.sub(r"<(pre|code)\b[^>]*>.*?</\1>", "", after_body, flags=re.DOTALL)
    leftover = len(re.findall(r"\*\*", body_no_code))
    assert leftover == 0, f"Leftover unparsed ** bold markers found: {leftover}"

    if args.html_out:
        Path(args.html_out).write_text(html_str, encoding="utf-8")

    if args.refresh_ctime and out_pdf.exists():
        out_pdf.unlink()

    HTML(string=html_str, base_url=str(md_path.parent)).write_pdf(str(out_pdf))
    stamp_metadata(
        out_pdf,
        title=cfg.get("title") or out_pdf.stem,
        author=cfg.get("author") or "",
        subject=cfg.get("description") or cfg.get("subtitle") or "",
        keywords=cfg.get("keywords") or ("一页纸总结, 刊物版PDF" if mode == "onepager" else "刊物版PDF"),
    )

    png_out: Path | None = None
    if args.png_out:
        png_out = Path(args.png_out).resolve()
    elif args.export_png:
        png_out = out_pdf.with_suffix(".png")

    ok = audit_pdf(
        out_pdf,
        mode=mode,
        preview_dir=Path(args.preview_dir) if args.preview_dir else None,
        png_out=png_out,
        png_dpi=args.png_dpi,
        min_font_pt=args.min_font_pt,
        strict_font=args.strict_font,
        strict_onepage=args.strict_onepage,
        expect_tail=args.expect_tail,
    )
    print(f"QA CHECK: mode={mode} | leftover ** = {leftover} | overall = {'PASS' if ok else 'FAIL'}")
    if not ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
