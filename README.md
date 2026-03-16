# Automated-customer-Lead

An automated B2B lead generation and outreach pipeline that scrapes the web for prospects, analyzes them using Google Gemini AI, and constructs personalized outreach emails. Integrates with Google Sheets and Gmail for end-to-end lead management.

## Features

- **Lead Scouting & Deep Crawling**: Scrapes the web for prospects and dives deep into their websites for actionable insights.
- **AI-Powered Analysis**: Utilizes Gemini AI to analyze raw data and generate structured lead profiles.
- **Automated Email Generation**: Constructs highly personalized email templates based on AI insights.
- **Google Sheets Integration**: Seamlessly syncs leads, statuses, and outputs with Google Sheets.
- **Dashboard UI**: A graphical interface to monitor and execute the pipeline steps.

## Setup

1. Clone the repository.
2. Create a `.env` file based on your Google API configuration (not included for security reasons).
3. Add your `credentials.json` to the `resources/` folder (not included for security reasons).
4. Install dependencies: `pip install -r requirements.txt`
5. Run the pipeline: `python main.py`

## Security

Sensitive files such as `.env`, `credentials.json`, `token.json`, and local databases are excluded from version control.
