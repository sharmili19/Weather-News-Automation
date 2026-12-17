# Weather-News-Automation

Sends one Gmail report every day with:

1. Weather (temperature, feels-like, condition, humidity, wind, rain probability, today's low/high, sunrise/sunset, air quality)
2. Top 2 international news headlines
3. Top 2 Indian news headlines

Weather comes from Open-Meteo (no key). News comes from NewsAPI.org, with RSS feeds (BBC, Al Jazeera, NYT, The Hindu, Times of India, NDTV, Indian Express) as an automatic backup if the key is missing or NewsAPI fails. Scheduling is done by GitHub Actions, not by Python.

## Project structure

```
Weather-News-Automation/
├── .github/workflows/weather_news.yml   # schedule + manual run
├── src/
│   ├── config.py               # reads .env / GitHub Secrets
│   ├── http_util.py            # HTTP with retries
│   ├── weather.py              # Open-Meteo
│   ├── news_common.py          # NewsAPI + RSS + duplicate removal
│   ├── international_news.py
│   ├── indian_news.py
│   ├── email_service.py        # HTML/plain-text email + Gmail SMTP
│   └── main.py
├── tests/test_all.py
├── main.py                     # run this
├── .env.example
├── .gitignore
└── requirements.txt
```

## 1. Get your credentials

**Gmail App Password** (not your normal password)
1. Google Account > Security > turn on 2-Step Verification.
2. Search "App passwords", create one named "Weather News", copy the 16 characters.

**NewsAPI key** (free): register at https://newsapi.org and copy the API key.

## 2. Run locally in VS Code (Windows, PowerShell terminal)

```powershell
cd Weather-News-Automation
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
If PowerShell blocks the activate script, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Open `.env` and fill it in (no quotes, no spaces around `=`):

```
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASSWORD=abcdefghijklmnop
RECEIVER_EMAIL=you@gmail.com
WEATHER_LOCATION=Chennai
WEATHER_LATITUDE=13.0827
WEATHER_LONGITUDE=80.2707
NEWS_API_KEY=your_newsapi_key
```

Then:

```powershell
python main.py --check-config     # shows which settings are present (secrets never printed)
python main.py --preview          # builds preview.html, opens in a browser, sends nothing
python main.py                    # sends the real e-mail
python -m unittest discover -s tests -t .    # run the tests
```

## 3. Put it on GitHub (never commit `.env`)

```powershell
git init
git add .
git status          # make sure .env is NOT listed
git commit -m "Weather and news automation"
git branch -M main
git remote add origin https://github.com/<your-username>/Weather-News-Automation.git
git push -u origin main
```

## 4. Add GitHub Secrets

Repository > **Settings > Secrets and variables > Actions > New repository secret**. Add these four:

| Name | Value |
|---|---|
| `GMAIL_ADDRESS` | your Gmail |
| `GMAIL_APP_PASSWORD` | the 16-character app password |
| `RECEIVER_EMAIL` | where to deliver the report |
| `NEWS_API_KEY` | your NewsAPI key |

Optional: under the **Variables** tab add `WEATHER_LOCATION`, `WEATHER_LATITUDE`, `WEATHER_LONGITUDE`. If you skip them, Chennai is used.

## 5. Test that the e-mail arrives

1. Repository > **Actions** tab > **Daily Weather and News Email** > **Run workflow** > Run.
2. Open the run. A green tick means it sent; check the inbox (and Spam the first time).
3. A red cross means failure: open the failed step. Look for the `ERROR:` line, e.g. "Missing required settings" (a secret name is wrong or empty) or "Gmail rejected the login" (use an App Password).

## Schedule

`cron: "30 3 * * *"` = 03:30 UTC = **09:00 AM IST**. To change the time, convert IST to UTC (subtract 5:30). GitHub may start scheduled runs a few minutes late during busy periods. On public repos, GitHub pauses scheduled workflows after 60 days without repository activity; re-enable from the Actions tab or push any commit.

## Safety notes

- Secrets are only read from environment variables, never hardcoded, never printed.
- `.env` is in `.gitignore`.
- The workflow's `concurrency` setting and a send-once SMTP flow prevent duplicate e-mails in one run.
- If weather or news fails, the e-mail still goes out with a "temporarily unavailable" note for that section.
