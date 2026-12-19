import os
import requests
from dotenv import load_dotenv

load_dotenv()

base_url = os.getenv("WORKATO_BASE_URL")
token = os.getenv("WORKATO_API_TOKEN")
#po_number =input("Enter PO number: ")
response = requests.get(
    f"{base_url}/po-search",
    headers={"api-token": token},
    params={"department": "finance"}
)

print(response.status_code)
print(response.text)
