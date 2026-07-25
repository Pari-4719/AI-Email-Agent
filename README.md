# AI Email Agent

A command-line AI agent built with Google's Gemini API that can read, search, and send emails via Gmail (IMAP/SMTP) using natural language instructions.

## Features

- **Send emails** — draft and send emails via natural language prompts
- **Read emails** — fetch the most recent emails from your inbox
- **Search emails** — search by sender or subject keywords
- Automatic function calling powered by Gemini, with retry logic on transient server errors

## Setup

1. Clone this repository:
   ```bash
   git clone https://github.com/<your-username>/AI-Email-Agent.git
   cd AI-Email-Agent
   ```

2. Create a virtual environment (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate   # Windows
   source venv/bin/activate  # macOS/Linux
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and fill in your own credentials:
   ```bash
   cp .env.example .env
   ```

   - `GEMINI_API_KEY`: Get one from [Google AI Studio](https://aistudio.google.com/apikey)
   - `EMAIL_ADDRESS`: Your Gmail address
   - `EMAIL_PASSWORD`: A Gmail **App Password** (not your regular password) — generate one from Google Account → Security → App Passwords

   > ⚠️ Never commit your real `.env` file. It's already excluded via `.gitignore`.

5. Run the agent:
   ```bash
   python agent.py
   ```

## Usage

```
🤖 AI Email Agent ready! Type 'exit' to quit.

Ask Agent > Send an email to john@example.com saying I'll be late
Ask Agent > Read my last 5 emails
Ask Agent > Search for emails from Amazon
```

## Notes

- If you only provide a first name instead of a full email address, the agent will ask you to confirm the exact recipient email before sending.
- Requires a Gmail account with 2-Step Verification enabled to generate an App Password.