# Pharma Morning Brief: manual

> Project overview: [README](../README.md). Live site: https://antelopecode.github.io/pharma-brief/. Plain-English guide: [GUIDE](../GUIDE.md).

A balanced, high-signal briefing on the global pharmaceutical world, built to be read (or heard) in **2-3 minutes** with your morning coffee - with a deeper evening edition when you have more time.

It collects the day's pharma news (big pharma, biotech, startups, M&A, rumours, regulatory, trends - worldwide), puts each story **in context**, analyses it through eight executive **lenses**, lists **upcoming catalysts**, and checks the draft against its sources. See Section 3 for what that check can and cannot do.

---

## 1. Quick start

Type in Claude Code:

| Command | What you get |
|---|---|
| `/pharma-news` | The **last 24 hours** - your daily 2-3 min morning read. |
| `/pharma-news evening` | A deeper **5-8 min** read with more stories + a Deep Dive. |
| `/pharma-news catchup` | Everything **since you last ran it** (after a few days away). |
| `/pharma-news since 2026-06-01` | From a specific date until now. |
| `/pharma-news evening catchup` | Combine modes (deep read, since last run). |
| *(just ask in chat)* | Look-back questions: *"what happened with orforglipron last month?"* - searches your saved archive. |

> **First-time note:** new slash commands only appear in the menu after you **restart Claude Code**. The automatic morning run does **not** need this (see Section 6).

---

## 2. What's in each digest

**Weekday brief (automatic):** a **Talking point**, a **TL;DR**, up to three **Top Stories** (each with *What happened*, *What it means* and analysis lenses) and the numbered **Sources**. It is kept to about three minutes.

**Deeper editions** (Saturday and Sunday, or `/pharma-news evening`) add more stories and synthesis. The Sunday edition looks forward at upcoming catalysts (FDA and EMA/CHMP decisions, earnings, readouts, conferences).

A story already covered earlier in the week should only reappear (prefixed *Developing:*) if there is a new fact.

### The eight analysis lenses
Applied 2-4 per story (never all - a forced lens is noise): **Financial & capital markets · Strategic & competitive · Commercial & market access · Scientific & clinical · Regulatory & legal · Geopolitical & macro · Leadership & organizational · Technology & innovation.**

---

## 3. Accuracy

**The writer is instructed to** trace every number, date, name and deal value to a source seen that run, rest market-moving facts on two sources or a primary one, label rumours, and say when a day is thin. These are instructions to an AI. Code does not verify them.

**Code does enforce:** the AI never writes links; citations to non-existent sources are removed; outlets in `engine/paywalled.txt` are left out; publisher pages returning "not found" are dropped; a run with too few articles or a near-empty draft stops.

**Grounding check** (`engine/checks.py` + the review pass):
- The page text of cited sources that can be opened is fetched and given to the checker. Google News links cannot be opened by the code.
- A code check looks for each figure in the text of the sources cited beside it (years and bare counts under 10 are skipped). It shows presence, not correct use.
- Two models compare claims with the sources: a **different model** from the writer (`review_model` in `PROVIDERS`), then the writer's own. If either flags a claim, one revision pass removes or softens it. Each checking call is limited to two tries of 150s so a busy model can't stall the run. DeepSeek has no second model configured, so it only checks itself.
- The footer of each brief names the checkers, says how many sources it could read, and lists unmatched figures. If the check or revision does not complete, the brief is still sent and says it was not checked. The AI check is disabled with `DIGEST_REVIEW=0`; the figure check still runs.

The on-demand Claude version (`/pharma-news`) searches the web instead and follows its own accuracy steps in the command file.

---

## 4. Tuning it (the files you'll actually edit)

| File | What it controls |
|---|---|
| [`pharma-news/watchlist.md`](../pharma-news/watchlist.md) | Companies, therapeutic areas, themes to always check. |
| [`pharma-news/catalysts.md`](../pharma-news/catalysts.md) | Known upcoming catalysts (powers Week Ahead). |
| [`pharma-news/config.json`](../pharma-news/config.json) | Delivery time, timezone, audio on/off + voice. |
| [`pharma-news/digest-template.md`](../pharma-news/digest-template.md) | The exact structure every digest follows. |
| [`.claude/commands/pharma-news.md`](../.claude/commands/pharma-news.md) | The engine - full methodology. Edit to change behaviour. |
| [`engine/feeds.txt`](../engine/feeds.txt) | News sources for the automatic (Gemini/DeepSeek) engine. |

Want it longer/shorter, more financial, focused on different companies? Edit `watchlist.md` or just ask me to adjust the command file.

---

## 5. Email delivery (Resend)

The morning run can email you the digest. It uses **Resend** with a **send-only** API key, stored privately at `~/.config/pharma-news/secrets.env` (chmod 600, outside this repo). The email mirrors the website: clickable headlines and `[n]` citations, a **Markets** table, and an **Upcoming catalysts** list. To share with other people without verifying an email domain, the run also posts a summary card to **Telegram** (see Section 8c).

**Setup (done if you see `Sent ✓`):**
1. Sign up free at [resend.com](https://resend.com) using the address you want the digest sent to.
2. **API Keys → Create** with **Sending access** (not Full - see security note below). Copy the `re_...` key.
3. Paste it into `secrets.env` over `PASTE_YOUR_RESEND_KEY_HERE`. Save.
4. Test: `python3 pharma-news/send_digest.py` → expect `Sent ✓`.

- **Test mode** only sends to your own signup address. To send to a different address or a custom "from," verify a domain in Resend and update `EMAIL_FROM`.
- The send script lives at [`pharma-news/send_digest.py`](../pharma-news/send_digest.py) (standard library only).

---

## 6. How the morning schedule works ⚠️ (read this)

The daily run is **fully in the cloud** (GitHub Actions) - laptop-independent, with nothing to keep open:

- **Mon-Fri:** the tight daily brief (last 24h).
- **Saturday:** **Week in Review** — a deep 7-day retrospective (the week's big picture and threads).
- **Sunday:** **Week Ahead** — a forward-looking preview of the coming week's catalysts and what to watch.
- **Last weekend of each month:** the Saturday/Sunday editions widen to a **Month in Review** (30-day retrospective) and **Month Ahead** (coming month).
- **Last weekend of December:** they widen once more to a **Year in Review** and **Year Ahead**. (Same schedule — `run_digest.py --auto` picks the edition from the date.)
- Each run generates the digest (Gemini by default), **emails it**, **posts a Telegram card**, archives it to the repo, and **publishes the website** - all without your Mac being awake.
- Start/stop it or trigger an on-demand run from the repo's **Actions** tab, or the Command Centre → **"Send & schedule."**
- **Timing:** the cloud tries at 02:17, 03:47 and 05:17 Rome; the first attempt that runs makes the brief and the others stop. GitHub often starts scheduled runs hours late, so the start times are deliberately early. For a punctual send you would need an outside timer that triggers the workflow. **Change the time/timezone** in the Command Centre → "Send & schedule", or with [`pharma-news/set_schedule.py`](../pharma-news/set_schedule.py). Daylight saving is handled by GitHub.
- The website footer shows a **"Last updated"** time, so a stalled run is visible at a glance. Critical failures (feeds down, thin digest, a failed send/publish) exit non-zero, so GitHub emails you the failure rather than failing silently. If the engine is **rate-limited or overloaded** (a common free-tier "model is overloaded" 503), the run retries it for ~50s. An optional **cross-engine fallback** (Gemini↔DeepSeek) can then take over so the brief still ships — but it's **off by default** (toggle it in the Command Centre under *Engine fallback*, or set the `PHARMA_ENGINE_FALLBACK` repo Variable). By default the run stays on your chosen engine and emails you if it's down, rather than spending on the paid engine.

### Which engine wrote it?
Every digest says so in its subtitle, for example **`Engine: Gemini (model)`** or **`Engine: Claude`**. Claude digests use inline linked sources; Gemini and DeepSeek digests use numbered `[n]` citations resolved in a Sources list.

For a richer read any time, run `/pharma-news` (Claude) by hand - it uses your Claude Code subscription, so it costs nothing extra. See `GUIDE.md`.

---

## 7. Listen to the brief

Two ways to hear a brief instead of reading it:

- **On the website (no install):** every brief has a **▶ Listen** button that reads it aloud via the browser's built-in speech synthesis — it uses the device's own voices and reads just the prose, skipping the title/date, the subtitle, citations, and sources. **Pause** keeps your place (tap again to resume from the same spot), and a small **restart** button next to it starts the brief over from the top. Nothing to generate; works offline.
- **As a saved audio file (macOS):** `python3 pharma-news/make_audio.py` (or **Listen to the audio brief** in the Command Centre) narrates the day's digest to `digests/audio/YYYY-MM-DD.m4a` via the macOS `say` engine. Voice: set `"audio_voice"` in [`config.json`](../pharma-news/config.json) (list voices with `say -v '?'`).

---

## 8. The automatic engine (Gemini or DeepSeek)

The automatic digest (cloud + local script) runs on one of two interchangeable, API-based engines - same methodology, same RSS news source, just a different brain. **Gemini is the primary engine; DeepSeek is the alternative.** Full details in [`engine/README.md`](../engine/README.md).

```bash
python3 engine/run_digest.py                       # morning, last 24h
python3 engine/run_digest.py --edition evening --hours 48
python3 engine/run_digest.py --email               # also email it
python3 engine/run_digest.py --engine deepseek     # force a specific engine for one run
```

**Switching engines (easy + quick):**
- **Command Centre → "Choose engine (Gemini / DeepSeek)"** sets it for both this Mac *and* the daily cloud run in one step.
- Under the hood it's the `PHARMA_ENGINE` setting (`gemini` | `deepseek`): in `secrets.env` for local runs, and as the repo **Variable** `PHARMA_ENGINE` for the cloud. Unset → Gemini when `GEMINI_API_KEY` is present, else DeepSeek.

**Keys & models (in `secrets.env`, and as GitHub Secrets for the cloud):**
- **Gemini:** `GEMINI_API_KEY` (free key from [aistudio.google.com](https://aistudio.google.com)); model `GEMINI_MODEL` (default `gemini-4-hydrogen`, free tier). If it fails, `gemini-3.8-flash` then `gemini-3.5-flash-lite` are tried (list in `engine/run_digest.py`). Google retires models over time and may keep answering under the old name, so the daily Heartbeat run reads its deprecation list (`pharma-news/check_models.py`) and fails, which emails you, when a model in use is rerouted or within 30 days of shutdown. On the free tier Google may use what you send to improve its products; this project sends only public news and the files in `pharma-news/`.
- **DeepSeek:** `DEEPSEEK_API_KEY`; model `DEEPSEEK_MODEL` (e.g. the cheap `deepseek-v4-flash`).
- Pulls news from [`engine/feeds.txt`](../engine/feeds.txt) (edit to change breadth).
- **Trade-off:** it can only summarise what the RSS feeds supply, so discovery is narrower than Claude's live web search - the honest cost of going self-hosted.
- **This is also your answer to "runs even if my laptop is closed":** because it's plain Python, you can schedule it with `cron` on an always-on server / Raspberry Pi / cloud function.

---

## 8b. Website & cloud

**Website (local):** `python3 site/build_site.py` renders every digest into a styled, browsable site at `site/public/index.html` - with an archive grid (engine badges), a forward-looking **catalyst timeline** (a category-mix row above the dated list), a markets strip whose %-move matches each brief's window (daily ~5-day, weekly ~7-day), and a one-click **▶ Listen** read-aloud on each brief (browser speech synthesis; skips citations and metadata). It also emits a subscribe-able **RSS feed** (`feed.xml`, auto-discovered by feed readers) and a subscribe-able **catalyst calendar** (`catalysts.ics`): click **Add to your calendar** in the Catalysts section to import the upcoming events, or subscribe your calendar app to `https://<your-pages-url>/catalysts.ics` so PDUFA dates, earnings, and readouts stay current with reminders. The archive index caps at the 30 most recent and links to a full `archive.html`, and a **Threads** view (`threads.html`) lets you follow a company, drug, or theme across the archive — newest-first, with snippets. (Instant search + Threads run off `search-data.js`, which is capped at the 500 most recent briefs so it can't grow without bound — generously over a year of dailies; older briefs stay reachable via the full archive and their own pages.) It opens with a **coverage chart** (your `watchlist.md` topics ranked by how many briefs mention them), and clicking a topic opens its storyline plus a **weekly-mentions trend** (tidy columns that get richer as the archive deepens); free text covers anything else. Topics match common **synonyms** too (e.g. "Lilly" counts toward Eli Lilly, "merger"/"acquisition" toward M&A — edit the `TOPIC_ALIASES` map in `build_site.py`). The site is also an **installable PWA**: a web app manifest + service worker mean you can "Add to Home Screen" on a phone and read/listen **offline** (the shell and recent briefs are precached). Both engines rebuild it automatically after each run. Open `index.html` in any browser.

**Tests:** `python3 -m unittest discover -s tests -t tests` runs the stdlib unit-test suite (offline, no keys) over the digest, website, email, and Telegram helpers. A `Tests` GitHub workflow runs them automatically on every push/PR, so a code regression is caught before it can reach the morning send. See [`tests/README.md`](../tests/README.md).

**Links:** the model never writes URLs. Headlines and citations come from the feeds; publisher links are preferred over Google News ones, missing pages are removed, and sources listed in [`engine/paywalled.txt`](../engine/paywalled.txt) are never cited. Edit that file if you have access to one of them.

**Reliability:** a daily **Heartbeat** run (`heartbeat.yml`) fails, so GitHub emails you, if no digest has been archived in over 2 days (a *silently* stalled schedule) or if a Gemini model in use is being retired.

**Cloud (GitHub Actions + Pages):** [`.github/workflows/pharma-digest.yml`](../.github/workflows/pharma-digest.yml) runs the digest every morning (Gemini by default), emails it, archives it, and publishes the website to **GitHub Pages** - all without your laptop. To go live:
1. Push this project to a (private) GitHub repo.
2. Add repo **Secrets**: `GEMINI_API_KEY`, `RESEND_API_KEY`, `EMAIL_TO`, `EMAIL_FROM` (and, to enable each option: `DEEPSEEK_API_KEY` + `DEEPSEEK_MODEL` for the fallback engine, `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` for Telegram, `SITE_URL` for absolute RSS links). Add repo **Variables**: `PHARMA_ENGINE` (`gemini` | `deepseek`), `GEMINI_MODEL` (default `gemini-4-hydrogen`; note `DEEPSEEK_MODEL` is a Secret, not a Variable), and optionally `PHARMA_ENGINE_FALLBACK` (`1` to let a busy/overloaded engine fall back to the other one; off by default).
3. **Settings → Actions → Workflow permissions → Read and write**; and **Settings → Pages → Source: GitHub Actions**.
4. The workflow runs on schedule, on the **Run workflow** button on demand, and can be paused/resumed from the Actions tab ("activate when I want").

---

## 8c. Telegram delivery (share without a domain)

Each cloud run also posts a short summary card - title, talking point, TL;DR, and a "read the full brief" link - to a **Telegram channel**. It's free, needs no email domain, and is the simplest way to share the brief with someone else (e.g. a colleague): just send them the channel link.

- Sender: [`pharma-news/send_telegram.py`](../pharma-news/send_telegram.py) (standard library only), wired via `run_digest.py --telegram`.
- Secrets: `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` (a `@channel`) in `secrets.env` and as GitHub Secrets. If `TELEGRAM_CHAT_ID` is unset, the step skips cleanly - the daily run is unaffected.
- The bot must be an **admin** of the channel to post.

---

## 9. File map

```
README.md                     ← project overview
docs/MANUAL.md                ← this manual
.claude/commands/
  pharma-news.md              ← the engine (methodology)
pharma-news/
  digest-template.md          ← digest structure
  watchlist.md                ← what to always track
  catalysts.md                ← catalyst calendar source
  config.json                 ← timezone, audio settings
  send_digest.py              ← email sender (Resend)
  check_models.py             ← warns when a Gemini model is being retired
  check_freshness.py          ← warns when no brief has appeared
  make_audio.py               ← audio narrator (macOS say)
  state.json                  ← remembers last run (powers catchup)
digests/
  YYYY-MM-DD.md               ← your daily archive
  audio/                      ← spoken briefs
engine/
  checks.py                   ← article text + figure check
  run_digest.py               ← the digest generator (Gemini default; cross-engine fallback is opt-in)
  feeds.txt                   ← RSS sources
  README.md                   ← engine guide
tests/                        ← unit tests (stdlib only) + golden fixtures
  README.md                   ← how to run them

Secrets (outside the repo, private):
  ~/.config/pharma-news/secrets.env   ← Resend + DeepSeek keys (chmod 600)
```

---

## 10. Security

- Secrets live **outside** the project folder, readable only by you (`chmod 600`). Never commit them.
- The Resend key should be **send-only** - even if leaked it can only send mail, never read your inbox.
- The DeepSeek key is spend-capped by your top-up balance.

---

## 11. Troubleshooting

| Symptom | Fix |
|---|---|
| `/pharma-news` not in menu | Restart Claude Code (commands load at startup). |
| Email `403 / error code 1010` | Cloudflare blocked it - the send script sets a User-Agent to avoid this; ensure you're on the latest `send_digest.py`. |
| Email `ERROR: missing RESEND_API_KEY` | Key not pasted/saved in `secrets.env`. |
| Email sends but doesn't arrive | Check spam; confirm `EMAIL_TO` is your Resend signup address (test mode). |
| Engine model error | Use a current model ID for the chosen engine (e.g. `gemini-4-hydrogen`, or `deepseek-v4-flash`) and check the provider's deprecation page. `python3 pharma-news/check_models.py` says whether a model in use is being retired. |
| No brief this morning | GitHub may be running late. Check the Actions tab; use **Run workflow** to start one - see Section 6. |

---

## 12. Roadmap

- ✅ On-demand + cloud-scheduled digest · email · **Telegram** · evening + weekend editions · audio · website (markets, catalyst timeline + category mix, **calendar subscribe** `.ics`, **▶ Listen** read-aloud, **Threads** topic view + **coverage** chart + per-topic **weekly trend**, **installable PWA + offline**, search, dark mode, "last updated") · thread-tracking / "what's new" tagging · archive search · accuracy pass + **grounding self-check** · self-maintaining catalysts · source date/times · DeepSeek engine
- 💡 Parked: WhatsApp (Business API isn't free/simple); a Claude-grade *cloud* digest (the on-demand `/pharma-news` already gives you Claude quality on your subscription).
- See `ROADMAP.md` for the full checklist.
