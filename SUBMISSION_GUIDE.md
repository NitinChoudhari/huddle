# Huddle — submission guide

Everything you need to finish and submit. Work top to bottom.

## The 4 deliverables (HackerEarth)

| # | Deliverable | What's done | What you do |
|---|-------------|-------------|-------------|
| 1 | **Project Deck (PDF, ≤10 slides, ≤20 MB)** | 10-slide deck built (`Huddle_Deck.pptx` / `.pdf`) | Add 2 screenshots to slide 7, rename to `TeamName_Deck.pdf`, export |
| 2 | **Demo video (MP4, ≤3 min, live walkthrough + voiceover, ≥720p)** | Script below | Record screen + voiceover, upload unlisted to YouTube |
| 3 | **Public GitHub repo (README ≤3 pages)** | Repo + README complete | Create public repo, push, paste URL |
| 4 | **Prototype / live link (up 30+ days)** | App is deployable (Procfile + gunicorn included) | Deploy to Render or Azure, paste URL |

---

## 1. Finish the deck (10 min)

- Run the app (see repo README), take **2 screenshots**: the **Action items** tab, and the **Loose ends** tab with a source line highlighted.
- Open `Huddle_Deck.pptx`, go to slide 7, drop each screenshot into the dashed frame.
- Update slide 10 with your real GitHub / live / video links (and teammates if any).
- Export: File → Export → PDF. Name it `YourTeamName_Deck.pdf`. Confirm it's ≤10 slides and ≤20 MB.

## 2. Record the demo video — 3-min script

Record your screen (OBS Studio is free, or Loom). Keep `DEMO_MODE=1` so nothing stalls. Speak naturally; this is the voiceover.

| Time | On screen | Say (voiceover) |
|------|-----------|-----------------|
| 0:00–0:18 | App home screen | "Every team has the same problem: decisions get made in meetings and Slack threads, and then they leak. A task gets mentioned but never owned. A question gets raised and dropped. This is Huddle — it turns any messy conversation into clear, accountable action." |
| 0:18–0:35 | Click the **Daily standup** sample | "I'll paste in a standup. This could be a meeting transcript, a Slack thread, an email chain." Click **Analyze**. |
| 0:35–1:05 | Results appear; show summary + **Action items** tab | "In a couple of seconds: a summary, and every action item with its owner, due date, and priority — pulled straight from the conversation." |
| 1:05–1:35 | Click **Loose ends** tab | "This is the part I care about most — loose ends. The merchant-ops notice has someone to draft it but no recipient. The rate-limiting question got parked with no owner. These are the things that normally fall through the cracks, and Huddle surfaces every one with the reason it's a risk." |
| 1:35–2:00 | Click any item → source line highlights left | "And none of this is a black box. Click any item and it highlights the exact line it came from in the original transcript. You can trust it, because it shows its receipts." |
| 2:00–2:20 | Click **Follow-up** tab → **Copy** | "Finally, a ready-to-send recap — owners, decisions, and open items — that you can paste straight into Slack." |
| 2:20–2:45 | (Optional) show the architecture slide or README diagram | "Under the hood it's a two-agent pipeline — an Analyst that extracts grounded structure, and an Editor that writes the recap — running on Azure OpenAI, with structured JSON output." |
| 2:45–3:00 | Back to home / logo | "Huddle: so no idea gets lost, and no task falls through the cracks. Thanks for watching." |

Tips: 1080p, clean browser (hide bookmarks/tabs), do a dry run once, keep it under 3:00 hard.

## 3. Push to GitHub (5 min)

```bash
cd huddle
git init && git add . && git commit -m "Huddle - Microsoft Build AI"
# create a PUBLIC repo on github.com, then:
git remote add origin https://github.com/NitinChoudhari/huddle.git
git branch -M main && git push -u origin main
```
`.env` is gitignored, so no secrets leak. Confirm the repo is **public**.

## 4. Deploy a live link (15 min)

The repo ships with a `Procfile` and `gunicorn`, so it's deploy-ready.

### Option A — Render (fastest, free)
1. render.com → New → Web Service → connect your GitHub repo.
2. Build command: `pip install -r requirements.txt`
3. Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`
4. Add environment variables (Render dashboard → Environment):
   - For a fully-working judge demo, set a real provider: `PROVIDER=azure` (or `openai`) + the matching keys, and `DEMO_MODE=0`.
   - If you'd rather not expose a key for 30 days, set `DEMO_MODE=1` — the 3 sample conversations work fully; other inputs show a friendly "configure a provider" message. (A real key with a low usage cap is the better look.)
5. Deploy. Paste the live URL into slide 10 + the submission form.

### Option B — Azure App Service (scores Microsoft-stack points)
- Create a Python 3.12 Web App, deploy from GitHub Actions or `az webapp up`.
- Startup command: `gunicorn app:app`
- Set the same env vars under Configuration → Application settings.

> Whichever you pick, the link must stay up **30+ days** after the deadline.

---

## Suggested order for your remaining hours
1. **Deploy** (Option A) and confirm the live link works — this unblocks the deck + video links.
2. **Screenshots → finish deck → export PDF.**
3. **Record + upload the video.**
4. **Push GitHub**, then fill the submission form: deck PDF, video link, repo URL, live URL.
5. Submit with buffer before 11:59 PM IST — don't cut it to the wire.
