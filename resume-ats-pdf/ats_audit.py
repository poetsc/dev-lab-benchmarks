#!/usr/bin/env python3
"""
Zero-dependency Resume PDF ATS text-layer, glyph & two-column auditor (Poppler pdftotext).
Usage:
  python3 ats_audit.py *.pdf --keywords Python,PostgreSQL,Redis,Kubernetes,gRPC,flash-sale
  python3 ats_audit.py my_resume.pdf --anchors EXPERIENCE:SKILLS --keywords Go,SQL,Docker
"""
import argparse
import re
import subprocess
from pathlib import Path


def run_pdftotext(pdf_path: Path, extra_args: list[str]) -> str:
    cmd = ["pdftotext", *extra_args, str(pdf_path), "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"pdftotext failed on {pdf_path}")
    return proc.stdout


def count_bad_glyphs(text: str) -> tuple[int, int]:
    fffd = 0
    pua_or_ctrl = 0
    for ch in text:
        cp = ord(ch)
        if cp == 0xFFFD:
            fffd += 1
        elif (0xE000 <= cp <= 0xF8FF) or (cp < 32 and ch not in ("\n", "\r", "\t", "\x0c")):
            pua_or_ctrl += 1
    return fffd, pua_or_ctrl


def match_keyword(text: str, kw: str) -> bool:
    pat = r"(?<![A-Za-z0-9_+#])" + re.escape(kw) + r"(?![A-Za-z0-9_+#])"
    return re.search(pat, text, flags=re.IGNORECASE) is not None


def detect_layout_gutter(layout_text: str) -> bool:
    """Detect wide multi-column horizontal gutters (10+ spaces between non-space runs)."""
    gutter_lines = 0
    for ln in layout_text.splitlines():
        s = ln.strip()
        if len(s) >= 24 and re.search(r"\S {10,}\S", s):
            gutter_lines += 1
    return gutter_lines >= 3


def check_anchors(raw: str, anchors: list[tuple[str, str]]) -> bool:
    for first, second in anchors:
        i1, i2 = raw.find(first), raw.find(second)
        if i1 == -1 or i2 == -1 or i1 > i2:
            return False
    return True


def audit_pdf(pdf_path: Path, keywords: list[str], anchors: list[tuple[str, str]]) -> dict:
    stream = run_pdftotext(pdf_path, [])
    layout = run_pdftotext(pdf_path, ["-layout"])
    tokens = len(re.findall(r"[A-Za-z0-9_+#.-]+", stream))
    fffd, pua = count_bad_glyphs(stream)
    hits = [k for k in keywords if match_keyword(stream, k)]
    order_ok = check_anchors(stream, anchors) if anchors else True
    has_gutter = detect_layout_gutter(layout)

    if tokens < 25:
        verdict = "FAIL (0 text layer / outlined or raster)"
    elif fffd >= 1:
        verdict = f"FAIL ({fffd} U+FFFD + {pua} PUA corrupt glyphs)"
    elif pua >= 1:
        verdict = f"WARN ({pua} PUA icon-font glyphs)"
    elif not order_ok or has_gutter:
        verdict = "WARN (two-column order / gutter collision)"
    elif len(hits) < len(keywords):
        verdict = f"WARN (missing {len(keywords) - len(hits)} keywords)"
    else:
        verdict = "PASS"

    return {
        "file": pdf_path.name,
        "tokens": tokens,
        "bad": f"{fffd}/{pua}",
        "hits": f"{len(hits)}/{len(keywords)}",
        "col": "GUTTER" if has_gutter else ("ORDER" if not order_ok else "OK"),
        "verdict": verdict,
    }


def parse_anchors(raw: str) -> list[tuple[str, str]]:
    out = []
    for pair in raw.split(","):
        if ":" in pair:
            a, b = pair.split(":", 1)
            if a.strip() and b.strip():
                out.append((a.strip(), b.strip()))
    return out


def main():
    p = argparse.ArgumentParser(description="Audit resume PDFs with Poppler pdftotext")
    p.add_argument("pdfs", nargs="+")
    p.add_argument("--keywords", default="Python,PostgreSQL,Redis,Kubernetes,gRPC,flash-sale")
    p.add_argument("--anchors", default="EXPERIENCE:SKILLS", help="Comma-separated A:B order checks")
    args = p.parse_args()
    kws = [k.strip() for k in args.keywords.split(",") if k.strip()]
    anchors = parse_anchors(args.anchors)

    print(f"{'PDF File':<30} | {'Toks':>4} | {'FFFD/PUA':>8} | {'KWs':>4} | {'Layout':<6} | Verdict")
    print("-" * 102)
    for f in args.pdfs:
        r = audit_pdf(Path(f), kws, anchors)
        print(f"{r['file']:<30} | {r['tokens']:>4} | {r['bad']:>8} | {r['hits']:>4} | {r['col']:<6} | {r['verdict']}")


if __name__ == "__main__":
    main()
