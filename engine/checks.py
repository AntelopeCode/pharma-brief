"""
Checks on a draft brief that don't rely on the writer's word.

  read_articles()      fetch the page text of the cited sources that can be opened
  unmatched_figures()  figures in the draft that its cited source text never mentions

Stdlib only — no pip installs.
"""

import concurrent.futures
import html
import http.client
import re
import urllib.request

MAX_ARTICLES = 25
MAX_ARTICLE_CHARS = 6000
MIN_ARTICLE_WORDS = 120      # less than this is a cookie wall or a teaser, not an article

_CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def citations(text: str) -> list[int]:
    return [int(n) for group in _CITE.findall(text) for n in group.split(",")]


# --------------------------------------------------------------------------- #
#  Article text
# --------------------------------------------------------------------------- #
def extract_text(page: str) -> str:
    """The prose of a web page: its longer <p> paragraphs."""
    page = re.sub(r"(?is)<(script|style|nav|footer|aside)\b.*?</\1>", " ", page)
    paragraphs = []
    for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", page):
        p = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).split())
        if len(p.split()) > 8:
            paragraphs.append(p)
    text = "\n".join(paragraphs)
    return text[:MAX_ARTICLE_CHARS] if len(text.split()) >= MIN_ARTICLE_WORDS else ""


def fetch_article(url: str) -> str:
    """Page text, or '' if it can't be read. Google News links only forward in a browser."""
    if "news.google.com" in url or not url.startswith(("http://", "https://")):
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "pharma-digest/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return extract_text(r.read(2 * 1024 * 1024).decode("utf-8", "replace"))
    except (OSError, http.client.HTTPException, ValueError):
        return ""


def read_articles(draft: str, items: list[dict]) -> dict:
    """{source number: page text} for the cited sources that could be read."""
    cited = [n for n in dict.fromkeys(citations(draft)) if 1 <= n <= len(items)]
    cited = [n for n in cited if "news.google.com" not in items[n - 1]["link"]][:MAX_ARTICLES]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        texts = pool.map(lambda n: fetch_article(items[n - 1]["link"]), cited)
    return {n: t for n, t in zip(cited, texts) if t}


# --------------------------------------------------------------------------- #
#  Figures
# --------------------------------------------------------------------------- #
# A number not glued to a name (GLP-1, RGB-17, Q3, CD19 are labels, not figures).
_FIGURE = re.compile(
    r"(?<![A-Za-z0-9.,])(?<![A-Za-z]-)"
    r"(?P<currency>[$€£₹¥]\s?)?"
    r"(?P<number>\d+(?:,\d{2,3})*(?:\.\d+)?)"
    r"(?!\d)(?!(?:st|nd|rd|th)\b)"
    r"(?P<unit>\s?(?:%|per ?cent\b|(?:billion|million|trillion|bn|mn|crore|lakh)\b|[BMKx]\b))?")
_LABEL_BEFORE = re.compile(r"(?:\b(?:phase|type|stage|part|grade|cohort|no\.)[\s-]*(?:\d/)?)$", re.I)
# "December 31" and "within 24 hours" are dates and time windows, not facts to match.
_DATE_BEFORE = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+$")
_WINDOW_BEFORE = re.compile(r"\b(?:within|past|last|next)\s+$", re.I)
_WINDOW_AFTER = re.compile(r"^\s*(?:hours?|days?)\b", re.I)
_FLOOR_BEFORE = re.compile(r"\b(?:over|more than|above|at least)\s+$", re.I)
_UP_TO = re.compile(r"\b(?:up to|as much as)\b", re.I)
_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}
_WORDS.update({"thirty": "30", "forty": "40", "fifty": "50", "sixty": "60",
               "seventy": "70", "eighty": "80", "ninety": "90", "hundred": "100"})


def _norm(number: str) -> str:
    number = number.replace(",", "")
    return number.rstrip("0").rstrip(".") if "." in number else number


def _numbers_in(source: str) -> set:
    """Every number a source mentions, in digits or as a word."""
    found = {_norm(n) for n in re.findall(r"\d+(?:,\d{2,3})*(?:\.\d+)?", source)}
    found |= {_norm(f"{float(n) * 1000:.0f}")                     # "27k participants" = 27,000
              for n in re.findall(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)k\b", source)}
    found |= {_WORDS[w] for w in re.findall(r"[a-z]+", source.lower()) if w in _WORDS}
    return found


def _figures_in(line: str) -> list[tuple[str, str]]:
    """(as written, normalised) for each figure worth checking. Years and small bare
    counts are skipped: matching them by text says nothing."""
    line = _CITE.sub(" ", re.sub(r"\]\([^)]*\)", "]", line))
    line = re.sub(r"^\s*(?:#{1,6}\s*)?(?:\d+\.\s+)?", "", line)      # list/heading numbering
    out = []
    for m in _FIGURE.finditer(line):
        if _LABEL_BEFORE.search(line[:m.start()]):
            continue
        value = _norm(m["number"])
        before, after = line[:m.start()], line[m.end():]
        if _DATE_BEFORE.search(before) or (_WINDOW_BEFORE.search(before) and _WINDOW_AFTER.search(after)):
            continue
        bare = not (m["currency"] or m["unit"])
        if bare and value.isdigit() and (int(value) < 10 or 1990 <= int(value) <= 2100):
            continue
        out.append((m.group(0).strip(), value))
    return out


def _rounded_down(line: str, written: str, value: str, allowed: set) -> bool:
    """"over 25%" is supported by a source that says 25.7%."""
    before = line[:line.find(written)]
    if not _FLOOR_BEFORE.search(before):
        return False
    floor = float(value)
    return any(floor < float(x) < floor + 1 for x in allowed)


def dropped_up_to(draft: str, items: list[dict], articles: dict) -> list[str]:
    """Money figures a cited source gives as a ceiling ("up to $11.2bn", usually because
    part depends on milestones) that the draft states as if certain."""
    out = []
    for line in draft.split("## Sources")[0].splitlines():
        for m in _FIGURE.finditer(_CITE.sub(" ", line)):
            if not m["currency"]:
                continue
            if _UP_TO.search(_CITE.sub(" ", line)[max(0, m.start() - 30):m.start()]):
                continue
            number = re.escape(m["number"])
            ceiling = re.compile(rf"\b(?:up to|as much as)\s+(?:US)?[$€£]\s?{number}(?![\d.])", re.I)
            for n in citations(line):
                if 1 <= n <= len(items):
                    it = items[n - 1]
                    if ceiling.search(" ".join((it.get("title", ""), it.get("summary", ""), articles.get(n, "")))):
                        written = m.group(0).strip()
                        if written not in out:
                            out.append(written)
                        break
    return out


def unmatched_figures(draft: str, items: list[dict], articles: dict, extra: str = "") -> tuple[int, list]:
    """(figures checked, those not found). A figure must appear in the text of a source cited
    on its own line; a line with no citation may use any source the brief cites. `extra` is
    other permitted material (catalyst calendar, period timeline). Finding the number does
    not show it is used correctly."""
    def source_text(n):
        if not 1 <= n <= len(items):
            return ""
        it = items[n - 1]
        return " ".join((it.get("title", ""), it.get("summary", ""), articles.get(n, "")))

    body = draft.split("## Sources")[0]
    everything = _numbers_in(" ".join(source_text(n) for n in set(citations(body))) + " " + extra)
    extra_numbers = _numbers_in(extra)
    checked, missing = 0, []
    for line in body.splitlines():
        if "Window:" in line or "Engine:" in line or line.startswith("# "):
            continue
        cited = citations(line)
        allowed = (_numbers_in(" ".join(map(source_text, cited))) | extra_numbers) if cited else everything
        for written, value in _figures_in(line):
            checked += 1
            if value not in allowed and not _rounded_down(line, written, value, allowed) and written not in missing:
                missing.append(written)
    return checked, missing
