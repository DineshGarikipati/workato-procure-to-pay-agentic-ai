import os
import requests
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
BASE_URL = os.getenv("WORKATO_BASE_URL")
TOKEN = os.getenv("WORKATO_API_TOKEN")


def get_po_status(po_number: str) -> dict:
    """Look up a purchase order in the Workato P2P system.
    All amounts are in INR.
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

def search_pos(department: str = "", item: str = "", po: str = "") -> dict:
    """Find purchase orders in the Workato P2P system. All amounts are in INR.
    Every filter is optional. Use department for a team (Finance, IT),
    item for part of an item name (desk, keyboard), po for a PO number.
    Leave all empty to get ALL orders."""
    params = {}
    if department:
        params["department"] = department
    if item:
        params["item"] = item
    if po:
        params["po"] = po
    r = requests.get(
        f"{BASE_URL}/po-search",
        headers={"api-token": TOKEN},
        params=params,
        timeout=15,
    )
    if r.status_code == 404:
        return {"error": "No orders found."}
    return r.json()

def get_request_status(request_id: str = "", email: str = "", item: str = "") -> dict:
    """Check purchase requests that may still be waiting for approval.
    Use this when the user asks about a request they raised, or when a PO search finds nothing.
    Search by request_id if the user has it. Otherwise use their email, and item to narrow it.
    Item alone is not enough: ask for their email too. Never guess any value."""
    params = {}
    if request_id:
        params["request_id"] = request_id
    if email:
        params["email"] = email
    if item:
        params["item"] = item
    r = requests.get(
        f"{BASE_URL}/search-requests",
        headers={"api-token": TOKEN},
        params=params,
        timeout=15,
    )
    if r.status_code in (400, 404):
        return {"error": r.json().get("message", "No requests found.")}
    return r.json()

def create_purchase_request(email: str, item: str, quantity: float, unit_price: float, department: str, is_it_item: bool, confirmed: bool) -> dict:
    """Create a new purchase request in the Workato P2P system. All amounts are in INR.
    BEFORE calling this, show the user a short summary (item, quantity, unit price,
    department, email) and only call it after they say yes.
    The request then goes to a manager for approval in Slack.
    Use the email exactly as the user typed it. Never fix or complete it.
    Ask only if there is a missing department, missing unit price, missing quantity or missing item or missing email address and never ever guess the price, ask for clarification.
    Set is_it_item to true for computers, keyboards, mice, monitors, software and other tech. If unsure, ask the user. Always show is_it_item in the summary."""
    if not confirmed:
        return {"error": "Not created yet. Show the user a summary and ask them to confirm. Call again with confirmed=True only after they say yes."}
    r = requests.post(
        f"{BASE_URL}/create-prs",
        headers={"api-token": TOKEN},
        json={
            "email": email,
            "item": item,
            "unit": quantity,
            "single_item_price": unit_price,
            "department": department,
            "is_it_item": is_it_item,
        },
        timeout=15,
    )
    if r.status_code == 400:
        return {"error": r.json().get("message", "Price or quantity is invalid.")}
    return r.json()

st.markdown("<h1 style='color:#39FF14; font-weight:800; font-size:3.2rem;'>Procure-to-Pay Agent</h1>", unsafe_allow_html=True)
st.caption("Built by Dinesh Garikipati · Powered by Gemini and Workato")

if "chat" not in st.session_state:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    st.session_state.chat = client.chats.create(
        model="gemini-3.5-flash-lite",
       config=types.GenerateContentConfig(
        tools=[get_po_status, search_pos, get_request_status, create_purchase_request],
    system_instruction="You are a polite procurement assistant. If the user uses rude or derogatory words, calmly ask them to keep it professional, then carry on helping.",
),
    )

    st.session_state.messages = []
if "strikes" not in st.session_state:
    st.session_state.strikes = 0

if st.session_state.strikes >= 3:
    st.error("This chat has been closed because of repeated unprofessional language.")
    st.stop()
st.link_button("Chat with Genie", os.getenv("GENIE_URL"))
for role, text in st.session_state.messages:
    st.chat_message(role).write(text)

question = st.chat_input("e.g. What's the status of PO-261213205711?")
if question:
    st.chat_message("user").write(question)
    reply = st.session_state.chat.send_message(question).text or "Sorry, I couldn't find that. Try a PO number, a department or an item name."
    if "communication professional" in reply.lower():
        st.session_state.strikes += 1
    st.chat_message("assistant").write(reply)
    st.session_state.messages += [("user", question), ("assistant", reply)]
