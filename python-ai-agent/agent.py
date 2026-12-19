import os
import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
BASE_URL = os.getenv("WORKATO_BASE_URL")
TOKEN = os.getenv("WORKATO_API_TOKEN")


def get_po_status(po_number: str) -> dict:
    """Look up a purchase order in the Workato P2P system.
    po_number looks like PO-261213204850."""
    r = requests.get(
        f"{BASE_URL}/po-status",
        headers={"api-token": TOKEN},
        params={"po_number": po_number},
        timeout=15,
    )
    if r.status_code == 404:
        return {"error": "No purchase order with that number."}
    return r.json()


question = input("Ask me about a purchase order: ")

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=question,
    config=types.GenerateContentConfig(tools=[get_po_status]),
)

print(response.text)
