# HR Vacancy Watch — first-time setup (no coding required)

A self-hosted government vacancy tracker for MBA/PGDM HR, Personnel Management and Industrial Relations candidates in India, with particular attention to Uttar Pradesh.

**What is included:** 39 configured official recruitment pages/portals, Python notice scanner, persistent vacancy and alert history, Telegram new-notice and 3-day reminders, and a responsive GitHub Pages dashboard with Active / Needs review / Closed tabs, search, category, source-scope and education filters.

**Important:** This is an alerting aid, not an authoritative vacancy register or an eligibility decision. The dashboard initially contains no live vacancy records. The first workflow run collects results. A site may block automation, require JavaScript, have scanned PDFs, change structure or publish a notice outside the configured pages. Always check the official source and latest corrigenda. Some portal starting points need more specific URLs. No application, fee payment or login is automated.

## Step 1 — Create a free GitHub repository

Use a computer for this one-time setup.

1. Download and extract the supplied ZIP. The extracted folder is named `govt-hr-vacancy-alert`.
2. Open https://github.com and sign in or create a free account.
3. Click the **+** menu → **New repository**. Name it `hr-vacancy-watch`.
4. Choose **Public** (needed for the straightforward free Pages/standard Actions setup). Do not put personal documents or secrets in it. Optionally tick **Add a README file** so the default branch is created. Click **Create repository**.
5. Open the repository, click **Add file → Upload files**, and drag the *contents* of the extracted folder (not the outer folder itself) into the upload area. Keep folder structure. Commit to the default branch (usually `main`). If GitHub warns about replacing its placeholder README, use the supplied README.
6. Confirm the repository root contains these files/folders:

   - `tracker.py`, `requirements.txt`, `config.yml`, `state.json`, `README.md`
   - `docs/` (contains index.html, data.json, manifest and icons)
   - `tests/` (contains test_tracker.py)
   - `.github/workflows/track.yml` (hidden on some computers)

**Important:** If the hidden `.github` folder did not upload, manually add the workflow. In GitHub click **Add file → Create new file**, type the full filename `.github/workflows/track.yml`, paste the contents of the extracted workflow file, and commit. On Windows enable View → Show → Hidden items; on macOS press Command+Shift+. to show hidden files. Do not create a second workflow if the existing one is already there.

## Step 2 — Create your Telegram bot

1. In Telegram, find the official verified **@BotFather** account.
2. Send `/newbot`, choose a display name, and then choose a unique username ending in `bot`.
3. BotFather gives you a token. **Keep it private.** Never paste it into the public repository, screenshots, chat messages, README, or config file.
4. Open the new bot's chat and tap **Start**. Send it a message, such as `hello`.
5. Find your chat ID: on a private/incognito browser window, visit the official Telegram API address below, replacing TOKEN with your own secret token:

   `https://api.telegram.org/botTOKEN/getUpdates`

   Look for the update containing your own message and the number in `"chat":{"id":123456789,...}`. Copy just that number (not your username). If `result` is empty, send the bot another message and refresh. Close the private browser window afterwards. The token is a password; avoid sharing the URL or using third-party sites. If it is exposed, revoke it in BotFather and generate a new one.

## Step 3 — Add the two secrets in GitHub

In your GitHub repository:

1. Open **Settings → Secrets and variables → Actions**.
2. Click **New repository secret**.
3. Create **TELEGRAM_BOT_TOKEN** with the BotFather token.
4. Create **TELEGRAM_CHAT_ID** with your numeric chat ID.

These secrets are read at run time, not published in the dashboard, and are not included in the source files. Do not add them as public repository variables.

## Step 4 — Enable the pipeline and website

1. In the repository, open **Settings → Actions → General**. Make sure GitHub Actions are allowed and, under **Workflow permissions**, select **Read and write permissions** if that control is available. Save. The workflow uses write access only to store vacancy state and publish pages.
2. Open **Settings → Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions** (not “Deploy from a branch”). Do not select a GitHub template; this project already includes a workflow.
3. Open the **Actions** tab. If prompted, enable workflows. Select **Track HR vacancies and publish dashboard**.
4. Click **Run workflow**, keep the default branch, tick **test_telegram**, and click the green **Run workflow**. Wait for the run to finish. You should receive a message saying the bot is connected. If not, open the run log, check the secret names and values and confirm you sent your bot /start. It is safe to re-run the test.
5. Click **Run workflow** again; leave both checkboxes unticked. The scanner will check each enabled site, run tests, send alerts for detected active notices, store history, and deploy the dashboard. This can take several minutes.
6. Check **Settings → Pages** or the green deployment step for the real website URL. It typically looks like `https://YOUR-USERNAME.github.io/hr-vacancy-watch/`. Open that URL.

No payment card or paid server should be necessary for a public repository using standard GitHub-hosted runners. The repository and website are public. Your Telegram token/chat ID remain in encrypted repository secrets. Free hosting policies can change; check GitHub's billing settings rather than selecting paid runners.

## Step 5 — Add the dashboard to your phone

- **Android Chrome:** open the website → three-dot menu → Add to Home screen / Install app (wording varies).
- **iPhone Safari:** open the website → Share → Add to Home Screen.

The dashboard is an online web app with a web-app manifest. It does not require a native app store download or support offline browsing. It refreshes from `docs/data.json` on page load.

## What runs automatically

The default GitHub Actions schedule is 6 runs per day, at approximately **02:17, 06:17, 10:17, 14:17, 18:17 and 22:17 IST** (UTC cron is converted by the included schedule). Days left are calendar days in India, not the browser's local timezone. GitHub can delay or skip scheduled jobs; it also disables scheduled workflows after 60 days of no repository activity in public repositories.

- A notice with a verified past deadline is **CLOSED**; it stays in the history.
- A notice with a known current/future closing date is **ACTIVE** unless it explicitly has not opened or is closed/cancelled. On closing day the dashboard says “Due today”; check the actual cutoff (not always midnight).
- When no reliable closing date is extracted, the notice is **NEEDS REVIEW**, with “Date not found, check notification.” Conflicting or differently labelled dates remain unresolved rather than selecting the latest or earliest arbitrarily.
- The first run sends newly found active notices. Unverified historical notices are stored without a flood of alerts, until confirmed active. Later new undated notices may alert as NEEDS REVIEW.
- Once a notice is new and alertable, one Telegram message is sent; a separate reminder is sent once when its deadline enters the 3-day window. If a new vacancy already has 3 days or fewer, the messages are combined. A revised deadline can generate a new reminder. Closed vacancies do not trigger alerts.
- Telegram errors retain pending eligible alerts for retry. Alert keys and successfully sent reminders are committed to `state.json`. If an execution stops after Telegram receives a message but before the state commit, an occasional duplicate is possible.
- The dashboard shows coverage/health for each source. A missing vacancy on a later scan is not automatically closed: only explicit closure or the verified past date closes it. Last detected timestamps are retained.

## Which official sources are tracked?

**PSU:** NTPC, POWERGRID, BHEL, SAIL, GAIL, IndianOil, ONGC, Coal India, HAL, BEL, Cochin Shipyard, GRSE, Mazagon Dock.

**Banks:** IBPS SO, SBI, Bank of Baroda, Union Bank, PNB.

**Labour and welfare:** UPSC, UPPSC, UPSSSC, Ministry of Labour & Employment, UP Labour Department, V.V. Giri National Labour Institute.

**Teaching:** UGC NET (Management exam), IIM Lucknow, BHU, University of Allahabad, UP Education Service Selection Commission. UGC NET is an eligibility examination, not a vacancy; teaching positions may require NET, a PhD, or additional criteria.

**Institutes/projects:** AIIMS New Delhi/CRE, AIIMS Raebareli and Gorakhpur, IIT Kanpur, IIT (BHU), MNNIT Allahabad, NHM UP, NSDC. Representative institute pages are included, not all AIIMS/IIT/IIM/NIT campuses or state-level departments in India. Additional official sources can be added to config.

Many official notices disclose HR in the detailed PDF even if the listing says only “Specialist Officer” or “Management Trainee.” The scanner reads linked PDF text where available, with bounded navigation. It excludes common result/admit-card/call-letter links. It flags evidence near HR qualifications and accepts suitable alternative PG degrees/qualifications as a separate label. An HR term alone does not guarantee that a vacancy requires MBA HR; verify the role-specific education, experience, age, marks, and applicable reservation rules in the official advertisement. Some PDFs group many posts; each dashboard entry represents a **notice**, not necessarily a single post, and the education excerpt can refer to one of several posts.

## Change settings without programming

Open the repository's `config.yml` → click the pencil/Edit button → edit → Commit changes. It is the only configuration file you normally need.

- `hr_keywords` and `role_keywords`: add phrases using the same indentation and one bullet per line.
- `reminder_days: 3`: change the reminder interval if you want.
- `alert_unverified: true`: set false to avoid new date-unverified notices (verified active notices still alert).
- `bootstrap_alert_unknown: false`: false suppresses undated archive alerts on each source’s first scan.
- Set a source’s `enabled: false` to pause it.
- Add a new source by copying an entry; change `id` (unique), `name`, `category`, `location` (All India / Uttar Pradesh), `url` and `allowed_hosts`. The host is the domain without https://. Use only official recruitment pages and their official linked file hosts.
- `max_notices_per_source` and `max_listing_pages_per_source` bound scraping. Increase carefully if you need more archive coverage, and check Actions runtime. Robots rules and network/size restrictions are respected.

### Correct a missing date or add a missed notice

Open the official notice yourself and verify the application deadline. In `config.yml`, replace `manual_notices: []` with an entry following this example (the link/date are placeholders, not a real vacancy):

```yaml
manual_notices:
  - source_id: ntpc
    url: https://ntpc.co.in/path-to-actual-official-notice.pdf
    title: Executive Trainee (HR)
    deadline: "2027-01-31"
    eligibility: "HR-specialised degree accepted"
    education_evidence: "Verified MBA/PGDM HR qualification clause"
    status_override: null
```

Use the exact existing notice URL and source ID to correct a record, or provide a newly verified official notice URL. For confirmed cancellation, use `status_override: CLOSED`. For no known date, use `deadline: null`. Do not enter guessed dates. Run the workflow with **manual_only** ticked to immediately update manual notices and the site without crawling. Corrected dates and qualifications remain overridden on future runs until you change/remove the manual entry. (Removing an override does not erase stored history automatically.)

## Troubleshooting

| What you see | What to do |
|---|---|
| No workflow in Actions | Ensure `.github/workflows/track.yml` exists on the default branch. |
| Telegram test fails | Check exact secret names, bot token, numeric chat ID and that you started the bot. |
| Website is 404 | Set Pages source to **GitHub Actions**; run the full workflow; check deploy log. |
| Git push or permission failure | Enable Read and write permissions and check branch protection/repository rules. The default branch must allow the workflow to commit history. |
| Source says NEEDS REVIEW/PARTIAL | Visit the official link, check if it is JavaScript-only/blocked/empty, replace its URL with a public direct listing, or add a vetted manual notice. |
| Date not found | Read official notification; manually correct the date only if explicitly stated. Look for later corrigenda. |
| Too many irrelevant notices | Use education filters, edit keywords, disable sources, or reduce unverified alerts. |
| Older data than expected | Check Actions runs, re-enable the workflow if paused, and run it manually. |
| New notice not received | Check source health, verify it isn't already tracked, inspect the notice itself, or add it to manual_notices; check Telegram test. |

## Optional local testing (not required to deploy)

If you have Python 3.12:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m playwright install chromium
python tracker.py --no-alerts
python -m http.server 8000 --directory docs
```

Visit http://localhost:8000. Running locally modifies your local state/data only. To avoid real messages, keep `--no-alerts`. The tests use synthetic fixtures and do not contact Telegram.

## Reliability and maintenance

The parser is intentionally generic and conservative, not a custom API integration for every official organization. It reads public HTML and text PDFs, optionally renders JavaScript on selected public portals, and does not attempt to bypass CAPTCHA, login-only sites, robots restrictions or PDFs that require OCR. The optional browser renderer runs only after ordinary public access succeeds. Some source pages require JavaScript or a direct listing link and may need an update. Set a source’s render_js to true for optional browser rendering; the workflow installs Chromium. Dynamic forms requiring clicks or login remain manual. There is no guarantee of exhaustive coverage, same-day alerts, exact role extraction, or accurate automated eligibility. Generic job titles, multi-post PDFs, older reissued notices, duplicate notices under different URLs, and extension/cancellation notices that don't explicitly link the original can require manual reconciliation. A known closing date alone cannot prove that an application portal is currently accepting submissions. Use the official notice and application website as final authority.

The source health view distinguishes successful checks and partial/unreadable scans. It is not proof that every notice on a healthy source was retrieved. Scans are bounded, document sizes are capped, and only the first 45 pages of a PDF are processed. Closed history grows over time; do not delete state.json unless you intentionally want to reset alert history.

## Official documentation

- GitHub Actions workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- GitHub Pages workflows: https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages
- GitHub Actions billing: https://docs.github.com/en/actions/concepts/billing-and-usage
- Scheduled workflow caveats: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- Telegram BotFather: https://core.telegram.org/bots/tutorial
- Telegram Bot API: https://core.telegram.org/bots/api
