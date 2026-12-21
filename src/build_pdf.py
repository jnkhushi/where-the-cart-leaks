"""Render a Markdown file to PDF with an installed Chromium browser: python src/build_pdf.py reports/brief.md"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import markdown

CSS = """@page{size:A4;margin:14mm 17mm}body{font:9.6pt/1.4 'Segoe UI',Arial,sans-serif;color:#191919}
h1{font-size:18pt;margin:0 0 4pt}h2{font-size:12pt;margin:10pt 0 3pt;break-after:avoid}h3{font-size:10.5pt;margin:8pt 0 2pt;break-after:avoid}
p,ul,ol{margin:4pt 0}p:has(+table){break-after:avoid}li{margin:2pt 0}table{border-collapse:collapse;width:100%;margin:5pt 0;font-size:8.8pt;break-inside:avoid}
th,td{text-align:left;padding:3pt 6pt;border-bottom:.6pt solid #dcdcdc;vertical-align:top}th{color:#666;font-weight:600}
img{max-width:100%;max-height:88mm;display:block;margin:5pt auto;break-inside:avoid}code{font-size:8.8pt}a{color:#1757ac;text-decoration:none}"""
BROWSERS = ["google-chrome", "chromium", "chrome", "C:/Program Files/Google/Chrome/Application/chrome.exe", "msedge",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"]


def main(src):
    src = Path(src).resolve()
    browser = next((b for b in map(shutil.which, BROWSERS) if b), None)
    if not browser:
        sys.exit("No Edge, Chrome or Chromium found; the Markdown version has the same content.")
    body = markdown.markdown(src.read_text(encoding="utf-8"), extensions=["tables", "fenced_code", "sane_lists"])
    html, new = src.with_suffix(".tmp.html"), src.with_suffix(".tmp.pdf")
    new.unlink(missing_ok=True)
    html.write_text(f"<!doctype html><meta charset=utf-8><title>{src.stem}</title><style>{CSS}</style>{body}", encoding="utf-8")
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run([browser, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
                            f"--print-to-pdf={new}", html.as_uri()], check=True, capture_output=True, timeout=90)
            for _ in range(60):  # some browsers return before the file is written
                if new.exists() and new.read_bytes().rstrip().endswith(b"%%EOF"):
                    break
                time.sleep(1)
            else:
                sys.exit(f"{browser} did not produce a PDF.")
    finally:
        html.unlink()
    new.replace(src.with_suffix(".pdf"))
    print("Wrote", src.with_suffix(".pdf").name)


if __name__ == "__main__":
    main(sys.argv[1])
