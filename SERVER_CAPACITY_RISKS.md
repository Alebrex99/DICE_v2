# DICE — Server capacity & risk assessment

Answers the practical questions before running the study: **will the server hold? Does memory depend on the
number of participants? Is Postgres Essential-0 the right plan? Can we run two applications? And can GitHub
really serve our videos to N participants?**

Every item is tagged:
- **VERIFIED** — measured here, or stated in official documentation (link given).
- **POSSIBLE** — plausible but not tested; only a pre-test can settle it.

Measurements were taken with **Python 3.11.9 + pandas 2.2.2**, the same versions the app runs in production
(`requirements.txt` → `otree>=5.11.0,<=6.0.15`).

---

## Short answer

| Question | Answer |
|---|---|
| Does memory saturate with 200 participants? | **No — VERIFIED.** ~84 MB app + ~1.8 MB of participant data, against a 512 MB dyno. |
| Does memory depend on participants or on the app? | **On the app — VERIFIED.** Participant data is stored in the database and loaded one request at a time. |
| Is Postgres **Essential-0** enough? | **Yes, generously — VERIFIED.** We would use ~1.4 MB of 1 GB and **1 connection of 20**. |
| Do **two applications** work? | **Yes — VERIFIED.** Separate dynos, separate databases, nothing shared. ⚠️ But on **Eco** the dyno-hours pool *is* shared account-wide. |
| Can GitHub raw serve the videos to N participants? | **Technically yes, contractually not guaranteed — POSSIBLE risk.** This is the weakest link of the whole setup. |

---

## 1. Measured numbers

### Application baseline (constant, independent of participants) — **VERIFIED**

| Stack loaded | Resident memory |
|---|---|
| bare Python | 12.5 MB |
| + numpy | 23.5 MB |
| + pandas | 60.7 MB |
| + sqlalchemy / starlette / uvicorn | 74.1 MB |
| **+ otree.api (full app stack)** | **83.9 MB** |

→ **~84 MB baseline** before a single participant connects, against the **512 MB** of an Eco / Basic /
Standard-1X dyno ([dyno types](https://devcenter.heroku.com/articles/dyno-types)) → **~428 MB of headroom**.
*(Measured locally on Windows; a Linux dyno is normally in the same range or slightly lower.)*

### Per-participant data — **VERIFIED**

Each participant receives their own copy of the feed (`participant.tweets`), **pickled into the database** and
loaded back only while serving a request for that participant.

| Feed | Posts | Stored per participant | In RAM | Per page render |
|---|---|---|---|---|
| `sample_feed.csv` (FCP experiment feed) | 6 | **7.1 KB** | 9.2 KB | 5.4 KB |
| `sample_feed_comments.csv` (full DICE, 52 comments) | 18 | **32.7 KB** | 77.8 KB | 30.8 KB |

### Extrapolation — **VERIFIED (arithmetic on the above)**

| Participants | FCP feed, everything at once | Comments feed, everything at once |
|---|---|---|
| 200 | 1.8 MB | 15.2 MB |
| 500 | 4.5 MB | 38.0 MB |
| 2000 | 17.9 MB | 151.9 MB |

The "everything at once" column is a deliberate over-estimate: the app never holds all participants' data in
memory simultaneously (see §2).

---

## 2. How memory actually works here — **VERIFIED (oTree 6.0.15 source)**

- **Participant data lives in the database, not in RAM.** `participant.tweets` is serialised with `pickle` and
  written to a database field (`otree/database.py`: `pickle.dumps` → base64 on write, `pickle.loads` on read).
- **The server is a single process** — `workers=1` in `otree/cli/prodserver1of2.py`. One asynchronous worker
  serves everybody; there is no per-participant process or thread holding memory.
- **Peak memory ≈ 84 MB + (concurrent requests × 9–78 KB).** Even 100 genuinely simultaneous renders on the
  heaviest feed add under 10 MB.
- **The only moment when N matters** is `creating_session()`, which builds the feed copy for **all** seats in a
  single request: ~1.8 MB for 200 participants (irrelevant), meaningful only in the thousands.

**Conclusion: the number of participants is essentially irrelevant to RAM.** What consumes memory is the
Python/pandas stack, and that cost is paid once.

---

## 3. GitHub raw as the video host — what is actually guaranteed

This is where the doubts are legitimate, so it is worth separating **what works technically** from **what is
promised contractually**.

### What we tested — **VERIFIED**

A `HEAD` and a range request against one of our own videos on `raw.githubusercontent.com` returned:

- `Accept-Ranges: bytes` and a real **`206 Partial Content`** response → **progressive streaming works**; the
  browser fetches the video in chunks rather than downloading it whole before playing.
- `Via: 1.1 varnish`, `X-Served-By: cache-…`, `X-Cache: MISS` → raw is served **behind Fastly**, so there *is*
  edge caching.
- `Cache-Control: max-age=300` → that cache lasts only **5 minutes**.
- `Access-Control-Allow-Origin: *` → cross-origin embedding is allowed.
- `Content-Type: application/octet-stream` (not `video/mp4`) → browsers still play it, but the type is not the
  correct one.

**So: it plays, and it does not load our dyno at all** — the video travels *browser → GitHub*, never through
Heroku. Our server only sends a few KB of HTML.

### What GitHub documents — **VERIFIED**

| Item | What the docs say | Source |
|---|---|---|
| File size warning | *"If you attempt to add or update a file that is larger than 50 MiB, you will receive a warning from Git."* | [about large files](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) |
| **Hard file limit** | *"GitHub blocks files larger than 100 MiB."* | same |
| Browser upload | max 25 MiB | same |
| **Releases bandwidth** | *"We don't limit the total size of the binary files in the release or the bandwidth used to deliver them."* — this guarantee applies to **GitHub Releases**, not to raw files | same |
| **Raw-file bandwidth** | **Not documented at all.** There is no published quota, rate limit or SLA for `raw.githubusercontent.com` | — |
| Excessive use | *"If we determine your bandwidth usage to be significantly excessive in relation to other users of similar features, we reserve the right to suspend your Account, throttle your file hosting, or otherwise limit your activity until you can reduce your bandwidth consumption."* and *"we reserve the right — after providing advance notice — to delete repositories that we determine to be placing undue strain on our infrastructure."* | [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) |

**The key point is the absence of a documented limit.** There is no threshold to stay under, and GitHub
explicitly reserves the right to throttle at its own discretion. So the setup cannot be *guaranteed* — it can
only be observed to work.

### The volume we would generate — **VERIFIED (arithmetic on our real files)**

Our video folder holds 9 clips: eight between 1.7 MB and 7.7 MB (average ≈ 4 MB) plus one 36 MB file.
Assuming a feed of ~6 clips at ~4.5 MB:

| Participants | Video traffic | Video requests (minimum) |
|---|---|---|
| 200 | **≈ 5.4 GB** | ≥ 1,200 (many more counting range requests) |
| 500 | ≈ 13.5 GB | ≥ 3,000 |
| 2000 | ≈ 54 GB | ≥ 12,000 |

Two aggravating details: each video is usually fetched through **several range requests**, not one; and the
edge cache expires after **5 minutes**, so a batch of participants released together (a typical Prolific
release) largely bypasses the cache and hits the origin.

### Why this matters more than it looks — **POSSIBLE**

If a video fails to load or stalls, the participant still sees the post and the app still records the view.
**A delivery problem silently degrades the data instead of producing a visible error.** That is why this ranks
as the most serious open risk even though it does not touch our server.

### Mitigations, in order of effectiveness

1. **GitHub Releases** — the only GitHub option with an **explicit "no bandwidth limit"** statement in the
   docs, and it lifts the file-size cap too. Only the URLs in the CSV change.
2. **A real CDN / object storage** — Cloudflare R2 (egress free), Bunny, Backblaze B2. Best option for a large
   study; again only the CSV URLs change.
3. **jsDelivr** (<https://www.jsdelivr.com/>) — a free CDN in front of GitHub, better caching than raw, but it
   also operates under its own fair-use policy.
4. **Keep raw** — acceptable for a pilot or a small sample, not for hundreds of participants arriving together.

---

## 4. Is Postgres Essential-0 the right choice?

### Documented limits — **VERIFIED** ([Heroku Postgres plans](https://devcenter.heroku.com/articles/heroku-postgres-plans))

| Attribute | Essential-0 |
|---|---|
| Storage | **1 GB** |
| **Connection limit** | **20** |
| Table limit | 4,000 |
| Rollback / point-in-time recovery | **No** |
| Expected uptime | **99.5% per month** (up to ~4 h downtime) |
| Maintenance | **unannounced**, automatic version upgrades |
| Logs, extra credentials, expensive-query analysis | Not available |

### What we would actually use — **VERIFIED**

| Resource | Limit | Our usage | Margin |
|---|---|---|---|
| Storage | 1 GB | 200 × 7.1 KB ≈ **1.4 MB** (2000 participants ≈ 14 MB; with the comments feed ≈ 65 MB) | **> 99% free** |
| Connections | 20 | **1** — oTree creates the engine with `poolclass=StaticPool` (`otree/database.py`), i.e. a single reused connection, and runs a single process (`workers=1`) | **19 spare** |
| Tables | 4,000 | a handful created by oTree | irrelevant |

**Verdict: Essential-0 is correct and generously oversized for this study.** Storage and connections are not
plausible bottlenecks.

### The real caveats of the Essential tier — **VERIFIED (documented)**

- **No rollback.** There is no point-in-time recovery: if data is lost or the DB is reset, it is gone.
  → **Export the data as soon as the collection ends**, don't treat the database as archival storage.
- **99.5% uptime and unannounced maintenance.** A short interruption during the study is contractually allowed.
  → Prefer collecting in a defined window and check on the participants afterwards rather than assuming
  uninterrupted service for days.

---

## 5. Do two applications work?

### Architecture — **VERIFIED**

Each Heroku app is an independent unit: **its own dyno (its own 512 MB) and its own Postgres add-on (its own
1 GB / 20 connections)**. Nothing is shared between the two apps, so running the Instagram viewer and the
TikTok viewer side by side does **not** halve any resource.

### The two constraints that *are* real

| Constraint | Status | Detail |
|---|---|---|
| **Cost** | **VERIFIED** | Each live app needs its own dyno + database ≈ **$12/month**. Two apps ≈ $24/month, against the **$13/month** GitHub Student credit ([Heroku for GitHub Students](https://www.heroku.com/github-students/)). |
| **oTree Hub keys** | **VERIFIED (tested)** | **2 registrations per account**, consumed permanently. Four apps require two Hub accounts, with the same Heroku account connected to both. |
| **Eco dyno hours are pooled account-wide** | **VERIFIED** | *"This dyno hours pool is shared by all Eco dynos in your account"* — **1000 hours/month for $5**, and *"when you use all your Eco dyno hours … all Eco dynos on your account are forced to sleep for the rest of the month."* A month is ~730 h, so **two Eco apps running continuously (1460 h) would exhaust the pool**. Eco dynos do sleep after 30 minutes without traffic and *don't* consume hours while asleep, so intermittent use is fine — but for a data-collection window use **Basic** dynos, which are billed per app and never sleep. ([Eco dyno hours](https://devcenter.heroku.com/articles/eco-dyno-hours)) |

**Verdict: two applications are fine.** Plan for the cost and, if you choose Eco, for the shared hour pool.

---

## 6. Risk register

### Memory & server capacity

| # | Risk | Status | Assessment |
|---|---|---|---|
| 1 | 200 participants saturate dyno memory | **VERIFIED — not a risk** | 84 MB + 1.8 MB against 512 MB. Two orders of magnitude of margin. |
| 2 | Two applications exhaust the server | **VERIFIED — not a risk** | Separate dynos and databases; see §5. |
| 3 | Exceeding memory degrades or restarts the app | **VERIFIED (documented)** | Over quota the dyno swaps to disk, which *"degrades application performance"*; vastly exceeding it makes the dyno manager **restart the dyno with an R15 error**. ([dyno memory behavior](https://devcenter.heroku.com/articles/dyno-memory-behavior)) |
| 4 | The single worker process becomes a CPU/concurrency bottleneck on a simultaneous arrival burst | **POSSIBLE** | `workers=1` is verified; its effect is not. Pages are mostly static rendering, but a Prolific batch released at once is the stress moment. |
| 5 | Session creation for a very large N exceeds Heroku's 30-second request limit | **POSSIBLE** | The oTree source itself warns about the *"Heroku 30s timeout"* in bulk operations. Irrelevant at 200 seats. |

### Media delivery (GitHub raw)

| # | Risk | Status | Assessment |
|---|---|---|---|
| 6 | GitHub throttles or blocks our raw traffic | **POSSIBLE — highest open risk** | No documented quota to stay under, and GitHub reserves the right to throttle *"significantly excessive"* bandwidth at its discretion (§3). |
| 7 | Videos load slowly under a simultaneous burst | **POSSIBLE** | Edge cache lasts only 5 minutes, so a synchronised release largely reaches the origin (§3). |
| 8 | A failed video corrupts the data silently | **POSSIBLE** | The participant sees the post regardless and the view is recorded anyway — no visible error. |
| 9 | Bandwidth volume | **VERIFIED (arithmetic)** | ≈ 27 MB per participant → ≈ 5.4 GB at 200, ≈ 54 GB at 2000. |
| 10 | A file exceeds GitHub's limits | **VERIFIED** | Hard block above **100 MiB**; warning above 50 MiB. Our largest file is 36 MB, so within limits — but it alone is ~8× the average clip. |

### Database

| # | Risk | Status | Assessment |
|---|---|---|---|
| 11 | Essential-0 runs out of storage or connections | **VERIFIED — not a risk** | ~1.4 MB of 1 GB; 1 connection of 20 (§4). |
| 12 | Data loss with no recovery option | **VERIFIED (documented)** | Essential tier has **no rollback**. Export promptly after the study. |
| 13 | Interruption during the study | **VERIFIED (documented)** | 99.5% monthly uptime and **unannounced maintenance** are contractually allowed. |
| 14 | Without the Postgres add-on, sessions and data are wiped periodically | **VERIFIED (documented)** | The dyno filesystem is ephemeral and dynos cycle at least daily, so the SQLite fallback is erased. ([ephemeral filesystem](https://devcenter.heroku.com/articles/dynos#ephemeral-filesystem)) |

### Configuration & lifecycle

| # | Risk | Status | Assessment |
|---|---|---|---|
| 15 | A wrong/unreachable `data_path` crashes session creation | **VERIFIED — already happened** | A 404 on the CSV URL raises `HTTPError: HTTP Error 404: Not Found`. Fix: override `data_path` at session creation, or bundle the CSV locally. |
| 16 | The `web` dyno switches itself back on after being scaled to 0 | **VERIFIED — observed** | Triggered by opening/reloading oTree Hub, pressing *Connect*, or any Hub action. Check the Heroku **Activity** tab and re-verify the formation a day after teardown. |
| 17 | oTree Hub allows only 2 registered apps per account | **VERIFIED — tested** | Keys are consumed permanently; registering the same app on a second account burns the first key too. |
| 18 | Daily dyno restart interrupts a participant mid-session | **POSSIBLE** | Dynos cycle at least once every 24 h. Data already written is safe; an in-flight page is dropped. ([dyno restarts](https://devcenter.heroku.com/articles/dyno-restarts)) |

---

## 7. What the pre-test should actually measure

Memory and database are settled on paper. The pre-test should target what is still **POSSIBLE**:

1. **Simultaneous arrival** — as many people as possible opening the link within the same minute (simulating a
   Prolific batch). Watch response times, not RAM.
2. **Video loading, especially on mobile networks** — the item most likely to fail first, and the one that
   damages the data silently.
3. **Heroku Metrics during the run** — memory usage, response times, and any R14/R15 or H12 entries:
   <https://devcenter.heroku.com/articles/metrics#memory-usage>
4. **Session creation time** with the real number of seats.

**If problems appear, in order of effectiveness:** move the videos to GitHub Releases or a CDN → upgrade the
dyno (Standard-2X = 1 GB RAM) → split participants across several sessions.

---

## Sources

**Heroku**
- Memory usage metric & memory quota: <https://devcenter.heroku.com/articles/metrics#memory-usage>
- Dyno types and RAM per type: <https://devcenter.heroku.com/articles/dyno-types>
- Dyno memory behaviour (swap, R15 restart): <https://devcenter.heroku.com/articles/dyno-memory-behavior>
- Dyno restarts (daily cycling, release/config triggers): <https://devcenter.heroku.com/articles/dyno-restarts>
- Ephemeral filesystem: <https://devcenter.heroku.com/articles/dynos#ephemeral-filesystem>
- Scaling / dyno formation: <https://devcenter.heroku.com/articles/scaling>
- **Postgres plans and Essential-tier limits**: <https://devcenter.heroku.com/articles/heroku-postgres-plans>
- **Eco dyno hours (account-wide pool)**: <https://devcenter.heroku.com/articles/eco-dyno-hours>
- Billing and dyno costs: <https://devcenter.heroku.com/articles/usage-and-billing#dyno-usage-and-costs>
- GitHub Students offer: <https://www.heroku.com/github-students/>

**GitHub**
- File size limits (50 MiB warning / 100 MiB block) and Releases bandwidth statement:
  <https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github>
- Acceptable Use Policies (excessive bandwidth, throttling, undue strain):
  <https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies>
- jsDelivr (CDN alternative in front of GitHub): <https://www.jsdelivr.com/>

**oTree 6.0.15 (installed package)**
- `otree/database.py` — participant vars pickled into the DB; engine created with `poolclass=StaticPool`
- `otree/cli/prodserver1of2.py` — `workers=1`
- `otree/models/session.py` — note about the Heroku 30-second timeout

**Own measurements** — §1 and §3, taken with Python 3.11.9 + pandas 2.2.2 on the project's own CSVs and video
files, and with HTTP requests against our own `raw.githubusercontent.com` URLs.
