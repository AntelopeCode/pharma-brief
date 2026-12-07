#!/usr/bin/env python3
"""
Email today's Pharma Morning Digest via Resend (send-only API).

Usage:
    python3 send_digest.py [path/to/digest.md]

If no path is given, it emails today's digest: digests/YYYY-MM-DD.md

Secrets are read (in priority order) from:
    1. Environment variables: RESEND_API_KEY, EMAIL_TO, EMAIL_FROM
    2. ~/.config/pharma-news/secrets.env   (key=value lines; chmod 600)

This script intentionally uses only the Python standard library — no pip installs.
"""

import os
import re
import sys
import json
import time
import html as _html
import datetime
import http.client
import urllib.request
import urllib.error
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SECRETS_PATH = Path.home() / ".config" / "pharma-news" / "secrets.env"
RESEND_ENDPOINT = "https://api.resend.com/emails"
DEFAULT_SITE = "https://bestcodereverforsure.github.io/pharma-brief/"   # web home; override via SITE_URL
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
# Citation/markets/catalyst data logic is shared with the website renderer so the email
# and site can't drift apart — see pharma_render.py.
from pharma_render import (renumber_sources, parse_srcmap, parse_catalysts,
                           upcoming_catalysts, fetch_market, select_tickers, brief_market_days,
                           strip_md_pseudo_citations, tighten_link_spaces)
_RETRY_DELAYS = (0, 3, 8)


def _urlopen_retry(req, timeout: int = 30):
    """POST with retry on transient failures (429/5xx, dropped connection), mirroring
    run_digest.call_model. A momentary Resend/network blip must NOT fail the send — in
    the cloud a failed send aborts the whole job, costing the day's archive + publish.
    Returns (status, body); raises on a 4xx or after retries are exhausted."""
    last = None
    for delay in _RETRY_DELAYS:
        if delay:
            time.sleep(delay)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and delay != _RETRY_DELAYS[-1]:
                last = e
                continue          # transient — retry
            raise                  # 4xx (bad request/auth) — fail now
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            last = e
            if delay == _RETRY_DELAYS[-1]:
                raise
    raise last                     # exhausted retries

def redact(text: str) -> str:
    """Hide email addresses: the cloud run logs of a public repo are readable by anyone."""
    return re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>", text)


# Maps citation number -> source URL, so inline [n] markers become clickable links.
# Populated by prepare_digest() right before rendering; empty otherwise.
_SRCMAP: dict = {}

# --- Markets: same tickers + fetch as the website (pharma_render), rendered email-safe
#     here (inline styles, no JS/CSS classes) so the email carries the site's strip too. ---
def render_market_email(md: str) -> str:
    """Markets section for the email: the website's core tickers plus any extra company
    named in today's digest. Inline styles only (mail clients ignore <style>/classes).
    Returns "" if no quotes come back, so a flaky/blocked endpoint never breaks the email."""
    days = brief_market_days(md)
    if days is None:
        return ""                       # forward-looking brief: no backward % move
    data = fetch_market(select_tickers(md.lower()), days=days, timeout=8)
    if not data:
        return ""
    data = sorted(data, key=lambda x: x["pct"], reverse=True)
    mono = "ui-monospace,Menlo,Consolas,monospace"
    rows = []
    for x in data:
        # Green up, red down, neutral grey for ~flat (rounds to 0.0%). Grey rather than
        # literal white, which would be invisible on the email's white background.
        if round(x["pct"], 1) == 0:
            color, sign = "#8a8a8a", ""
        elif x["pct"] > 0:
            color, sign = "#2f6f4f", "+"
        else:
            color, sign = "#9c3b3b", ""
        rows.append(
            "<tr>"
            f'<td style="padding:6px 0;font-size:14px;border-bottom:1px solid #ececec">'
            f'{_html.escape(x["name"])} <span style="color:#8a8a8a;font-size:11px;font-family:{mono}">{x["t"]}</span></td>'
            f'<td style="padding:6px 0;text-align:right;font-size:13px;color:#8a8a8a;font-family:{mono};'
            f'border-bottom:1px solid #ececec">{x["last"]:.2f}</td>'
            f'<td style="padding:6px 0 6px 16px;text-align:right;font-size:13px;font-weight:600;color:{color};'
            f'font-family:{mono};border-bottom:1px solid #ececec">{sign}{x["pct"]:.1f}%</td>'
            "</tr>")
    return (
        '<hr style="border:none;border-top:1px solid #e3dfd4;margin:26px 0 0">'
        "<h2>Markets</h2>"
        '<table style="width:100%;border-collapse:collapse" cellpadding="0" cellspacing="0">'
        + "".join(rows) + "</table>"
        f'<p style="font-family:{mono};font-size:11px;color:#8a8a8a;margin:10px 0 0">'
        f"Source: Yahoo Finance, end-of-day prices ({days}-day change). Not investment advice.</p>")


# --- Catalyst timeline: same dated events as the website, grouped the same way,
#     rendered email-safe. Read from pharma-news/catalysts.md (mirrors build_site.py). ---
CATALYSTS_PATH = PROJECT_ROOT / "pharma-news" / "catalysts.md"


def render_catalysts_email() -> str:
    """Upcoming-catalysts list for the email (mirrors the website's timeline buckets),
    inline styles only. "" when there are no dated catalysts on file."""
    events = parse_catalysts(CATALYSTS_PATH)
    # The email is always today's brief, so look forward from today: past catalysts are dropped
    # and the rest bucketed by the shared helper (mirrors the website timeline exactly).
    groups = upcoming_catalysts(events)
    if not groups:
        return ""
    mono = "ui-monospace,Menlo,Consolas,monospace"
    parts = ['<hr style="border:none;border-top:1px solid #e3dfd4;margin:26px 0 0">',
             "<h2>Upcoming catalysts</h2>",
             f'<p style="font-family:{mono};font-size:12px;color:#7c7a70;margin:-2px 0 12px">'
             "Dates to watch — scheduled events that can move the sector: regulatory decisions, "
             "trial readouts, earnings, and major conferences.</p>"]
    rows_total = sum(len(g) for _, g in groups)
    rendered = 0
    for label, evs in groups:
        parts.append(f'<p style="font-family:{mono};text-transform:uppercase;letter-spacing:.08em;'
                     f'font-size:11px;color:#8b635c;margin:16px 0 4px">{label}</p>')
        parts.append('<table style="width:100%;border-collapse:collapse" cellpadding="0" cellspacing="0">')
        for e in evs:
            rendered += 1
            # No border under the very last row — otherwise it doubles up with the Markets
            # section's rule below and reads as an empty band.
            bb = "" if rendered == rows_total else "border-bottom:1px solid #ececec"
            d = e["date"].strftime("%b %d, %Y")
            parts.append(
                "<tr>"
                f'<td style="padding:5px 12px 5px 0;font-size:12px;color:#8a8a8a;font-family:{mono};'
                f'white-space:nowrap;vertical-align:top;{bb}">{d}</td>'
                f'<td style="padding:5px 0;font-size:14px;{bb}">'
                f'{_html.escape(e["label"])}</td>'
                "</tr>")
        parts.append("</table>")
    return "".join(parts)


def load_secrets() -> dict:
    """Load secrets from env vars, falling back to the secrets.env file."""
    secrets = {}
    if SECRETS_PATH.exists():
        for line in SECRETS_PATH.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            secrets[k.strip()] = v.strip().strip('"').strip("'")
    # Env vars win over the file.
    for k in ("RESEND_API_KEY", "EMAIL_TO", "EMAIL_FROM", "SITE_URL"):
        if os.environ.get(k):
            secrets[k] = os.environ[k]
    return secrets


def find_digest(arg_path: str | None) -> Path:
    if arg_path:
        return Path(arg_path).expanduser().resolve()
    today = datetime.date.today().isoformat()
    return PROJECT_ROOT / "digests" / f"{today}.md"


def md_inline(text: str) -> str:
    """Minimal inline markdown -> HTML (links, bold, italic, clickable [n] citations)."""
    text = _html.escape(text)
    text = tighten_link_spaces(strip_md_pseudo_citations(text))   # shared pre-cleanups
    # Positively mark the minority of DIRECT publisher links with a ✓ (the rest go via the
    # Google News aggregator and can redirect) — matches the website, low-noise.
    def _emlink(m):
        label, url = m.group(1), m.group(2)
        mark = ('<span style="color:#466362;font-size:.8em" title="Direct link to the publisher"> ✓</span>'
                if "news.google.com" not in url else "")
        return f'<a href="{url}">{label}</a>{mark}'
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _emlink, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    # Make bare [n] citation markers clickable, linking to their source.
    if _SRCMAP:
        # html.escape the URL: it comes from the Sources list (a feed link), not from the
        # already-escaped body text, so a stray quote could otherwise break out of href="".
        text = re.sub(r"\[(\d+)\]", lambda m: (
            f'<a href="{_html.escape(_SRCMAP[m.group(1)])}" style="color:#8b635c;text-decoration:none;'
            f'font-weight:600">[{m.group(1)}]</a>' if m.group(1) in _SRCMAP else m.group(0)), text)
    return text


def prepare_digest(md: str) -> str:
    """Renumber sources by order of appearance and arm the citation->URL map."""
    global _SRCMAP
    md = renumber_sources(md)
    _SRCMAP = parse_srcmap(md)
    return md


def published_stamp() -> str:
    """A fixed 'Published' line for email (clients can't run JS, so we can't localize
    to the reader live). Stamped in Europe/Rome — the timezone the brief is built for."""
    try:
        from zoneinfo import ZoneInfo
        now = datetime.datetime.now(ZoneInfo("Europe/Rome"))
        when = now.strftime("%a, %b %d, %Y · %H:%M %Z")
    except Exception:
        when = datetime.datetime.now().strftime("%a, %b %d, %Y · %H:%M")
    return (f'<p style="font-family:ui-monospace,Menlo,monospace;font-size:12px;color:#7c7a70;'
            f'margin:2px 0 14px">Published {when} <span style="opacity:.7">'
            f'(Rome time)</span></p>')


def _md_fragment(md: str) -> str:
    """Convert the digest's markdown subset to an HTML fragment (no page wrapper)."""
    lines = md.splitlines()
    out, in_list, in_quote = [], False, False

    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def close_quote():
        nonlocal in_quote
        if in_quote:
            out.append("</blockquote>")
            in_quote = False

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            close_list()
            close_quote()
            continue
        if line.startswith("### "):
            close_list(); close_quote()
            h = line[4:]
            if h.rstrip().endswith("{major}"):
                h = re.sub(r"\s*\{major\}\s*$", "", h)
                out.append('<div style="font-family:ui-monospace,Menlo,monospace;text-transform:uppercase;'
                           'letter-spacing:.14em;font-size:11px;color:#8b635c;margin:16px 0 2px">Major story</div>')
                out.append(f'<h3 style="margin:.2em 0;color:#8b635c">{md_inline(h)}</h3>')
            else:
                out.append(f"<h3>{md_inline(h)}</h3>")
        elif line.startswith("## "):
            close_list(); close_quote()
            out.append(f"<h2>{md_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            close_list(); close_quote()
            out.append(f"<h1>{md_inline(line[2:])}</h1>")
        elif line.strip() in ("---", "***", "___"):
            close_list(); close_quote()
            out.append("<hr>")
        elif line.startswith("> "):
            close_list()
            if not in_quote:
                out.append('<blockquote>')
                in_quote = True
            out.append(f"<p>{md_inline(line[2:])}</p>")
        elif line.startswith("- ") or line.startswith("* "):
            close_quote()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{md_inline(line[2:])}</li>")
        else:
            close_list(); close_quote()
            out.append(f"<p>{md_inline(line)}</p>")

    close_list(); close_quote()
    return "\n".join(out)


def md_to_html(md: str, extra_html: str = "") -> str:
    """Wrap the digest body in the email page; `extra_html` is appended after the body."""
    body = _md_fragment(md)
    # Drop the 'Published' stamp in right after the H1 title.
    stamp = published_stamp()
    body = body.replace("</h1>", "</h1>\n" + stamp, 1) if "</h1>" in body else stamp + body
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f5f5f7;">
<div style="max-width:680px;margin:0 auto;padding:28px 32px;background:#ffffff;
            font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
            color:#1d1d1f;line-height:1.55;font-size:15px;">
{body}
{extra_html}
</div></body></html>"""


def email_html(md: str, web_url: str | None = None) -> str:
    """Assemble the full email: digest body, then Upcoming catalysts, Markets, and the
    Sources list LAST (moved out of the body to the very end, below markets). When `web_url`
    is given, the headline links to the brief's page on the website — one click from inbox
    to the full web version (the page is already deployed by the time delivery runs)."""
    idx = md.find("\n## Sources")
    body_md, sources_md = (md[:idx], md[idx + 1:]) if idx != -1 else (md, "")
    # Drop a trailing rule so we don't get a double horizontal line before catalysts.
    body_md = re.sub(r"\n+---\s*$", "", body_md)
    extra = render_catalysts_email() + render_market_email(md)
    if sources_md.strip():
        extra += _md_fragment(sources_md)
    out = md_to_html(body_md, extra)
    if web_url:
        out = re.sub(
            r"<h1>(.*?)</h1>",
            rf'<h1><a href="{_html.escape(web_url)}" style="color:inherit;text-decoration:none">\1</a></h1>',
            out, count=1, flags=re.S)
    return out


def main() -> int:
    # --preview: render the email to an HTML file (no keys needed) so anyone can
    # see what the emailed digest looks like without sending anything.
    args = sys.argv[1:]
    if "--preview" in args:
        rest = [a for a in args if a != "--preview"]
        digest_path = find_digest(rest[0] if rest else None)
        if not digest_path.exists():
            print(f"ERROR: digest not found: {digest_path}", file=sys.stderr)
            return 3
        out = Path(rest[1]).expanduser() if len(rest) > 1 else (PROJECT_ROOT / "samples" / "email-preview.html")
        out.parent.mkdir(parents=True, exist_ok=True)
        pmd = prepare_digest(digest_path.read_text(encoding="utf-8"))
        web_url = DEFAULT_SITE.rstrip("/") + "/" + digest_path.stem + ".html"
        out.write_text(email_html(pmd, web_url=web_url), encoding="utf-8")
        print(f"Email preview written ✓ -> {out}")
        return 0

    secrets = load_secrets()
    api_key = secrets.get("RESEND_API_KEY")
    to_addr = secrets.get("EMAIL_TO", "")
    recipients = [a.strip() for a in re.split(r"[,;]+", to_addr) if a.strip()]
    from_addr = secrets.get("EMAIL_FROM", "onboarding@resend.dev")

    if not api_key or not recipients:
        print("ERROR: missing RESEND_API_KEY or EMAIL_TO.\n"
              f"Set them as env vars or in {SECRETS_PATH}", file=sys.stderr)
        return 2

    digest_path = find_digest(sys.argv[1] if len(sys.argv) > 1 else None)
    if not digest_path.exists():
        print(f"ERROR: digest not found: {digest_path}", file=sys.stderr)
        return 3

    md = prepare_digest(digest_path.read_text(encoding="utf-8"))
    # Subject = first H1 line if present, else a default.
    subject = next((l[2:].strip() for l in md.splitlines() if l.startswith("# ")),
                   f"Pharma Morning Digest — {datetime.date.today().isoformat()}")
    web_url = (secrets.get("SITE_URL") or DEFAULT_SITE).rstrip("/") + "/" + digest_path.stem + ".html"

    html_body = email_html(md, web_url=web_url)
    # One message per recipient, so nobody sees anyone else's address. A failure for one
    # doesn't stop the rest; the first error code is returned so the run still fails.
    rc = 0
    for i, recipient in enumerate(recipients, 1):
        if i > 1:
            time.sleep(0.6)                       # stay under Resend's rate limit
        code = send_one(api_key, {"from": from_addr, "to": [recipient], "subject": subject,
                                  "html": html_body, "text": md}, f"{i}/{len(recipients)}")
        rc = rc or code
    return rc


def send_one(api_key: str, message: dict, label: str) -> int:
    req = urllib.request.Request(
        RESEND_ENDPOINT, data=json.dumps(message).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json",
                 "User-Agent": "pharma-digest/1.0 (+https://resend.com)"},
    )
    try:
        status, _ = _urlopen_retry(req, timeout=30)
        print(f"Sent ✓  ({status})  -> recipient {label}")
        return 0
    except urllib.error.HTTPError as e:
        print(f"ERROR {e.code} (recipient {label}): {redact(e.read().decode('utf-8', 'replace'))}",
              file=sys.stderr)
        return 4
    except urllib.error.URLError as e:
        print(f"ERROR: network failure: {e.reason}", file=sys.stderr)
        return 5
    except (http.client.HTTPException, OSError) as e:
        print(f"ERROR: network failure: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
