"""Command line: python -m bookagent book.pdf --pages 10-15"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from .agent import Agent
from .ocr import BaiduOCR, load_pages
from .report import to_markdown


def run(ocr, agent, pages, out, limit=None, log=print):
    out = Path(out)
    (out / "solutions").mkdir(parents=True, exist_ok=True)
    images = dict(pages)
    texts = []
    for number, image in pages:
        log(f"OCR page {number}")
        texts.append((number, ocr.read(image)))
    questions = agent.extract(texts)[:limit]
    log(f"Found {len(questions)} questions")
    results = []
    for i, q in enumerate(questions, 1):
        key = hashlib.sha256((q["text"] + agent.model).encode()
                             + images[q["page"]]).hexdigest()[:20]
        saved = out / "solutions" / f"{key}.json"
        if saved.exists():
            solution = json.loads(saved.read_text(encoding="utf-8"))
        else:
            log(f"Solving {i}/{len(questions)}")
            try:
                solution = agent.solve(q, images[q["page"]])
            except Exception as e:  # one bad question must not lose the whole run
                log(f"  failed: {e}")
                results.append({"question": q, "error": str(e)})
                continue
            saved.write_text(json.dumps(solution, ensure_ascii=False), encoding="utf-8")
        results.append({"question": q, "solution": solution})
        # written after every question, so a stopped run still leaves a report
        (out / "report.md").write_text(to_markdown(results), encoding="utf-8")
    (out / "report.md").write_text(to_markdown(results), encoding="utf-8")
    (out / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def main():
    ap = argparse.ArgumentParser(prog="bookagent")
    ap.add_argument("book", help="PDF, image, or folder of page images")
    ap.add_argument("--pages", help="e.g. 1-5,9")
    ap.add_argument("--max-questions", type=int)
    ap.add_argument("--out", default="output")
    ap.add_argument("--lang", default="CHN_ENG", help="Baidu language_type")
    args = ap.parse_args()

    from dotenv import load_dotenv
    load_dotenv()
    missing = [k for k in ("BAIDU_API_KEY", "BAIDU_SECRET_KEY", "ANTHROPIC_API_KEY")
               if not os.getenv(k)]
    if missing:
        sys.exit(f"Missing settings: {', '.join(missing)} (see .env.example)")

    import anthropic
    ocr = BaiduOCR(os.environ["BAIDU_API_KEY"], os.environ["BAIDU_SECRET_KEY"],
                   Path(args.out) / "ocr_cache", args.lang)
    agent = Agent(anthropic.Anthropic(max_retries=5),
                  os.getenv("MODEL", "claude-sonnet-5-6"))
    run(ocr, agent, load_pages(args.book, args.pages), args.out, args.max_questions)
    print(f"Done: {args.out}/report.md")


if __name__ == "__main__":
    main()
