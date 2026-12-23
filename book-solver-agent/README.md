# Book Solver Agent

Reads a book with Baidu OCR, finds the practice questions, searches the web to rate
their difficulty, solves them step by step and double-checks each answer.

    PDF/images -> Baidu OCR -> extract questions -> search + solve -> second check -> report.md

## Setup
1. Create an OCR app in the Baidu AI Cloud console to get an API Key and Secret Key,
   and enable the high-accuracy general text recognition API (accurate_basic).
2. Get an Anthropic API key. Web search must be enabled for your organization.
3. Install and configure:

        python -m venv .venv
        source .venv/bin/activate      # Windows: .venv\Scripts\activate
        pip install -r requirements.txt
        cp .env.example .env           # then fill in the keys

## Use

    python -m bookagent mybook.pdf --pages 10-12 --max-questions 5

Results are in `output/report.md` and `output/results.json`. Rerunning reuses OCR text
and saved solutions. Question extraction runs again, so changed wording is solved again.

## Limits
- Each question costs at least two LLM calls plus web searches. Start small.
- "Passed second AI check" is not proof that an answer is correct.
- Many questions have no published rating; those are labelled "AI estimate".
- Page images and text are sent to Baidu and Anthropic.
- Only process books you have the right to use, and don't commit them or the output.

## Test

    pip install pytest
    python -m pytest -q
