# Pharma Morning Brief

An automated news briefing on the pharmaceutical industry. Every day it collects the news, has an AI write a short brief with analysis, has two AI models and a code check test that draft against its sources, then sends it by email and Telegram and publishes it on a website.

**[Read the latest brief](https://antelopecode.github.io/pharma-brief/)** · [Follow on Telegram](https://t.me/pharma_morning_brief) · [Archive](https://antelopecode.github.io/pharma-brief/archive.html)

<a href="https://antelopecode.github.io/pharma-brief/"><img src="docs/screenshot.png" width="600" alt="The website showing the brief for 7 December 2026"></a>

## The problem

Keeping up with a whole industry means scanning many outlets every day. This turns that into a read of about three minutes: what happened, what it means, and the sources to check it.

- **Weekdays:** a talking point, a summary and up to three top stories.
- **Saturday:** the week in review. **Sunday:** the week ahead. At month and year end these widen to cover the month or the year.
- **Also on the site:** upcoming regulatory and earnings dates (with a calendar feed), topic threads across the archive, search, read-aloud and offline reading.

## How it works

```mermaid
flowchart LR
    A[News feeds] --> B[Filter: paywalled, duplicate, dead links]
    B --> C[AI writes the brief]
    C --> D[Two AI models check claims]
    D --> H[Code checks figures]
    H --> E[Code attaches links and sources]
    E --> F[Archive and website]
    F --> G[Email and Telegram]
```

It runs on GitHub Actions, so no personal computer needs to be on. The writer is Google's Gemini on its free tier, with backup models if one is unavailable; DeepSeek and Claude can be used instead. The code is Python using only the standard library, and the website is static files on GitHub Pages.

## What is guaranteed, and what is not

| Enforced by code | Asked of the AI, not guaranteed |
|---|---|
| Links are never written by the AI; they come from the news feeds | Every factual claim carries a citation |
| Citations to sources that do not exist are removed | Important facts rest on two sources or a primary one |
| Listed paywalled outlets are left out | Rumours are labelled |
| Publisher pages that return "not found" are dropped | Coverage is balanced |
| Too few articles or a near-empty draft stops the run | The analysis is sound |
| Figures not found in their cited sources are named in the footer | |
| The footer names the checking models, says how many sources it could read, and says so if the check did not complete | |

## Limits

- The writer reads **headlines and short summaries**. The checker also reads the full page for cited sources it can open, but links that pass through Google News cannot be opened by the code.
- Finding a figure in a source does not show it is used correctly. Years and small counts are not checked.
- The checkers are themselves AI, one of them the writer's own model and both from the same company. It is not human fact-checking and it can miss errors.
- The analysis is the model's interpretation, not expert or investment advice.
- Many links still pass through Google News before reaching the publisher.
- Scheduled runs on GitHub can start hours late.

## Problems found and fixed

| What went wrong | What changed |
|---|---|
| The AI made up links for headlines | The AI no longer writes links at all; invented ones were removed from the archive |
| Google retired the model in use, and requests kept succeeding under the old name | A daily check reads Google's retirement list and raises an alert ([`check_models.py`](pharma-news/check_models.py)) |
| The footer would have claimed a fact-check even if the check had failed to run | The footer now reports what actually happened |
| The writing model checked its own work, from headlines alone | A different model now checks alongside it, with full pages where they open, plus a code check on figures ([`checks.py`](engine/checks.py)) |
| One scheduled run a day was easy to miss or delay | Three attempts a day; the first one to run wins and the rest stop |

## Built with AI

This was built with AI coding assistants, including Claude Code.

## Run it yourself

You need Python 3.11 or newer and a free Gemini API key in `~/.config/pharma-news/secrets.env` as `GEMINI_API_KEY=...`.

```bash
python3 engine/run_digest.py
```

```bash
python3 -m unittest discover -s tests -t tests
```

Setup, scheduling and delivery are covered in the [manual](docs/MANUAL.md). There is also a [plain-English guide](GUIDE.md).

*An independent personal project. Not affiliated with any company mentioned. Not investment advice.*
