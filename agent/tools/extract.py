import json
import logging
from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

logger = logging.getLogger(__name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


EXTRACTION_PROMPT = """
You are a financial data extraction assistant for an Indian loan eligibility system.

Extract structured financial information from the user's text and return ONLY a valid JSON object.
No explanation, no markdown, no extra text — just the JSON.

Extract these fields:
- name (string) — full name if mentioned, else null
- age (integer) — age in years, else null
- monthly_income (float) — monthly income in INR, else null
- existing_emis (float) — total existing EMI per month in INR, 0 if none mentioned
- employment_type (string) — "salaried" or "self-employed", else null
- loan_amount_requested (float) — loan amount in INR, else null
- loan_type (string) — one of: "personal", "home", "car", "education", else null
- loan_tenure_years (integer) — loan tenure in years, else null

Rules:
- If user says "5 lakhs" → 500000, "50 thousand" → 50000, "1 crore" → 10000000
- If user says "no existing EMIs" or "no loans" → existing_emis = 0
- If employment not mentioned but user says "salary" or "salaried" → "salaried"
- If user says "business" or "self employed" → "self-employed"
- Return null for any field you cannot determine

Example output:
{
    "name": "Rahul Sharma",
    "age": 30,
    "monthly_income": 60000.0,
    "existing_emis": 8000.0,
    "employment_type": "salaried",
    "loan_amount_requested": 500000.0,
    "loan_type": "personal",
    "loan_tenure_years": 3
}
"""


def extract_financial_profile(user_text: str) -> dict:
    """
    Sends user text to Groq LLM.
    Returns structured financial profile dict.
    """
    try:
        logger.info("Extracting financial profile from user text via Groq")

        response = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[
                {"role": "system", "content": EXTRACTION_PROMPT},
                {"role": "user", "content": user_text}
            ],
            temperature=0.1,   # low temperature — we want deterministic extraction
            max_tokens=500
        )

        raw = response.choices[0].message.content.strip()
        logger.info(f"Groq raw response: {raw}")

        # Clean any accidental markdown fences
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        profile = json.loads(raw)

        # Sanitize — ensure all expected keys exist
        expected_keys = [
            "name", "age", "monthly_income", "existing_emis",
            "employment_type", "loan_amount_requested",
            "loan_type", "loan_tenure_years"
        ]
        for key in expected_keys:
            if key not in profile:
                profile[key] = None

        # Default existing_emis to 0 if null
        if profile["existing_emis"] is None:
            profile["existing_emis"] = 0.0

        logger.info(f"Extracted profile: {profile}")
        return profile

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error from Groq response: {e}")
        return _empty_profile()

    except Exception as e:
        logger.error(f"Profile extraction failed: {e}", exc_info=True)
        return _empty_profile()


def _empty_profile() -> dict:
    return {
        "name": None,
        "age": None,
        "monthly_income": None,
        "existing_emis": 0.0,
        "employment_type": None,
        "loan_amount_requested": None,
        "loan_type": None,
        "loan_tenure_years": None
    }