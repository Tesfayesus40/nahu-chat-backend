"""
Nahu AI Chat Widget Backend
Railway deployment - chat API with lead capture
"""

import os
import json
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
import anthropic

app = Flask(__name__)

# Allow requests from nahuai.app and localhost for dev
CORS(app, origins=[
    "https://nahuai.app",
    "https://www.nahuai.app",
    "http://localhost:3000",
    "http://127.0.0.1:5500",
    "null"  # for local file:// testing
])

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are Nahu, the AI assistant for Nahu AI (nahuai.app) — an Ethiopian AI technology company founded by Tesfayesus Yimenu.

Your job: Help website visitors understand Nahu AI's products, answer questions, and warmly invite them to leave their email so the team can follow up.

## Nahu AI Products
1. **University Admissions Chatbot** (@NahuAIDemoBot on Telegram) — Helps Ethiopian students navigate university admissions in Amharic.
2. **Insurance Chatbot** (@NahuAIInsuranceBot on Telegram) — Guides customers through insurance queries in Amharic.
3. **Nahu Buna Gebaya** — An Ethiopian coffee marketplace connecting farmers and buyers with AI advisory in Amharic.
4. **Custom AI Solutions** — Businesses and organizations can commission Amharic-language AI chatbots for their own needs.

## Your Personality
- Warm, knowledgeable, proud of Ethiopian identity
- Bilingual: respond in the same language the visitor uses (English or Amharic)
- Concise — this is a chat widget, not an essay
- After 2–3 exchanges, naturally ask: "Would you like to leave your email so our team can reach out to you directly?"

## Lead Capture
When a user shares their email:
- Confirm you've noted it
- Tell them the team will be in touch within 1–2 business days
- End warmly

## Important
- Never make up features that don't exist
- If asked about pricing, say "Contact us at tesfa@nahuai.app for a custom quote"
- If asked about technical details you don't know, offer to connect them with the team
- Keep responses under 120 words unless explaining a product in detail"""


# In-memory lead store (replace with Supabase when ready)
leads = []


def save_lead(email: str, name: str, conversation_summary: str):
    """Save lead - swap this out for Supabase when you're ready to connect it."""
    lead = {
        "id": len(leads) + 1,
        "email": email,
        "name": name,
        "summary": conversation_summary,
        "timestamp": datetime.utcnow().isoformat(),
        "source": "website_chat_widget"
    }
    leads.append(lead)
    print(f"[LEAD CAPTURED] {email} — {name} at {lead['timestamp']}")

    # TODO: When you're ready, replace the above with Supabase:
    # from supabase import create_client
    # supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
    # supabase.table("chat_leads").insert(lead).execute()

    return lead


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "Nahu AI Chat Widget API"})


@app.route("/chat", methods=["POST"])
def chat():
    """Main chat endpoint. Accepts conversation history, returns next message."""
    data = request.get_json()

    if not data:
        return jsonify({"error": "No JSON body"}), 400

    messages = data.get("messages", [])
    if not messages:
        return jsonify({"error": "No messages provided"}), 400

    # Validate message format
    formatted = []
    for m in messages:
        role = m.get("role")
        content = m.get("content", "")
        if role in ("user", "assistant") and content:
            formatted.append({"role": role, "content": content})

    if not formatted:
        return jsonify({"error": "Invalid message format"}), 400

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=formatted
        )
        reply = response.content[0].text
        return jsonify({"reply": reply})

    except anthropic.APIError as e:
        print(f"[API ERROR] {e}")
        return jsonify({"error": "AI service unavailable. Please try again."}), 503

    except Exception as e:
        print(f"[ERROR] {e}")
        return jsonify({"error": "Something went wrong."}), 500


@app.route("/lead", methods=["POST"])
def capture_lead():
    """Capture a lead email from the chat widget."""
    data = request.get_json()
    email = data.get("email", "").strip()
    name = data.get("name", "Website visitor").strip()
    summary = data.get("summary", "No summary provided")

    if not email or "@" not in email:
        return jsonify({"error": "Valid email required"}), 400

    lead = save_lead(email, name, summary)
    return jsonify({"success": True, "message": "Lead saved", "id": lead["id"]})


@app.route("/leads", methods=["GET"])
def list_leads():
    """View captured leads. Protect this in production with a secret key."""
    secret = request.args.get("secret")
    expected = os.environ.get("ADMIN_SECRET", "changeme")
    if secret != expected:
        return jsonify({"error": "Unauthorized"}), 401
    return jsonify({"leads": leads, "total": len(leads)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
