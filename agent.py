import os
import json
import time
import smtplib
import imaplib
import email
from email.mime.text import MIMEText
from email.header import decode_header

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors

# Load environment variables
load_dotenv()

# Initialize Gemini Client
client = genai.Client()

# Email account credentials (from .env)
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")

# =====================================================================
# 🛠️ EMAIL API TOOL DEFINITIONS (real Gmail SMTP/IMAP calls)
# =====================================================================

def send_email(to_email: str, subject: str, body: str) -> str:
    """Send an email to a recipient with a subject and body text."""
    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        return json.dumps({"status": "error", "message": "EMAIL_ADDRESS / EMAIL_PASSWORD missing in .env"})

    try:
        print(f"\n[Tool Executing] Sending email to {to_email}...")
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to_email

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.sendmail(EMAIL_ADDRESS, [to_email], msg.as_string())

        return json.dumps({
            "status": "success",
            "message": f"Email successfully sent to {to_email}",
            "details": {"to": to_email, "subject": subject}
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


def read_email(count: int = 5) -> str:
    """Read the most recent emails from the inbox. 'count' controls how many to fetch."""
    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        return json.dumps({"status": "error", "message": "EMAIL_ADDRESS / EMAIL_PASSWORD missing in .env"})

    try:
        print(f"\n[Tool Executing] Fetching latest {count} email(s)...")
        imap = imaplib.IMAP4_SSL(IMAP_SERVER)
        imap.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        imap.select("inbox")

        status, data = imap.search(None, "ALL")
        if status != "OK":
            return json.dumps({"status": "error", "message": "Could not search inbox."})

        email_ids = data[0].split()[-count:]
        email_ids.reverse()

        results = []
        for eid in email_ids:
            status, msg_data = imap.fetch(eid, "(RFC822)")
            if status != "OK":
                continue
            msg = email.message_from_bytes(msg_data[0][1])

            subject, encoding = decode_header(msg.get("Subject", ""))[0]
            if isinstance(subject, bytes):
                subject = subject.decode(encoding or "utf-8", errors="ignore")

            results.append({"from": msg.get("From", "Unknown"), "subject": subject})

        imap.logout()

        return json.dumps({"status": "success", "emails": results})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


def search_email(query: str) -> str:
    """Search for emails matching a specific search query (sender, topic, keyword)."""
    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        return json.dumps({"status": "error", "message": "EMAIL_ADDRESS / EMAIL_PASSWORD missing in .env"})

    try:
        print(f"\n[Tool Executing] Searching emails for query: '{query}'...")
        imap = imaplib.IMAP4_SSL(IMAP_SERVER)
        imap.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        imap.select("inbox")

        search_criteria = f'(OR FROM "{query}" SUBJECT "{query}")'
        status, data = imap.search(None, search_criteria)
        if status != "OK":
            return json.dumps({"status": "error", "message": "Search failed."})

        email_ids = data[0].split()[-10:]
        email_ids.reverse()

        results = []
        for eid in email_ids:
            status, msg_data = imap.fetch(eid, "(RFC822)")
            if status != "OK":
                continue
            msg = email.message_from_bytes(msg_data[0][1])

            subject, encoding = decode_header(msg.get("Subject", ""))[0]
            if isinstance(subject, bytes):
                subject = subject.decode(encoding or "utf-8", errors="ignore")

            results.append({"from": msg.get("From", "Unknown"), "subject": subject})

        imap.logout()

        return json.dumps({"status": "success", "query": query, "results": results})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


# Pass python functions directly into Gemini; the SDK enables Automatic Function Calling (AFC)
TOOLS = [send_email, read_email, search_email]

# =====================================================================
# 🔎 DYNAMIC MODEL SELECTION
#    Instead of hardcoding a model name (which can get deprecated or
#    be unavailable for your specific account), ask the API what is
#    actually available and pick the first working flash model.
# =====================================================================

def get_working_model(client):
    """Find the first available flash model that supports generateContent."""
    preferred_order = []
    fallback = []

    for m in client.models.list():
        name = m.name.replace("models/", "")
        actions = m.supported_actions or []
        if "generateContent" not in actions:
            continue
        if "flash" in name and "latest" in name:
            preferred_order.append(name)
        elif "flash" in name:
            fallback.append(name)

    candidates = preferred_order + fallback
    if not candidates:
        raise RuntimeError(
            "No supported flash model found for this API key. "
            "Run list_models.py to inspect what's available."
        )
    return candidates[0]

MODEL_NAME = get_working_model(client)
print(f"✅ Using model: {MODEL_NAME}")

# =====================================================================
# 🧠 AGENT LOGIC (with retry on transient 503 errors)
# =====================================================================

def run_agent(user_query: str, retries: int = 3):
    """Processes natural language, auto-calls tool if needed, and returns final answer."""
    print(f"\nUser: {user_query}")

    for attempt in range(1, retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=user_query,
                config=types.GenerateContentConfig(
                    tools=TOOLS,
                    system_instruction=(
                        "You are an intelligent AI Email Agent. Understand user intent and use "
                        "the provided email tools whenever an email operation (send, read, search) is required. "
                        "If no email action is required, reply directly. Summarize tool results clearly. "
                        "If the user gives only a first name (e.g. 'Rahul') instead of a full email address, "
                        "ask them for the recipient's exact email address before calling send_email."
                    )
                )
            )
            print(f"Agent: {response.text}")
            return

        except errors.ServerError as e:
            if attempt < retries:
                wait = 5 * attempt
                print(f"⚠️ Server busy (attempt {attempt}/{retries}). Retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"❌ Gemini server still unavailable after {retries} attempts: {e}")

        except errors.ClientError as e:
            print(f"❌ Client error (check model name / API key / request): {e}")
            return

        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return

# =====================================================================
# 🚀 CLI ENTRYPOINT
# =====================================================================

if __name__ == "__main__":
    print("🤖 AI Email Agent ready! Type 'exit' to quit.")
    while True:
        try:
            query = input("\nAsk Agent > ")
            if query.strip().lower() in ["exit", "quit"]:
                break
            if query.strip():
                run_agent(query)
        except KeyboardInterrupt:
            break