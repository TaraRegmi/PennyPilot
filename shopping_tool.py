import requests
import json
from pydantic import BaseModel, Field
from datetime import datetime
import os # Make sure this is at the top
from dotenv import load_dotenv # Make sure this is at the top
load_dotenv()

# NOTE: API_URL must match your running Flask server address
# This is crucial for agent communication with the API backend (app.py)
API_URL = "http://127.0.0.1:5000"

# --- Configuration for External Search API  ---
EXTERNAL_SEARCH_API_URL = os.getenv("GOOGLE_CUSTOM_SEARCH_ENDPOINT")
EXTERNAL_API_KEY = os.getenv("EXTERNAL_API_KEY")
google_custom_search_cx = os.getenv("GOOGLE_CUSTOM_SEARCH_CX")

# --- Pydantic Models for Function Parameters ---

class AddWishlistParams(BaseModel):
    """Parameters for adding or updating a shopping wishlist item."""
    item_name: str = Field(description="The name of the item (e.g., 'Sony TV').")
    current_price: float = Field(description="The current price of the item.")
    target_price: float = Field(description="The desired price to buy at (optional).")
    link: str = Field(description="The direct URL to the product page.") # <--- Ensure this is present

class PurchaseItemParams(BaseModel):
    """Parameters for executing a purchase command."""
    item_name: str = Field(description="The exact name of the item to be purchased.")
    price: float = Field(description="The final dollar price of the item.")

# Define the Tool Schema
class SearchWebParams(BaseModel):
    """Parameters for searching the web for a specific item."""
    query: str = Field(description="The exact item description to search for (e.g., 'white dress price').")

class LogComplexItemParams(BaseModel):
    """Parameters for logging a new item found on the web that has a specific price and URL."""
    item_name: str = Field(description="The exact name of the product found.")
    current_price: float = Field(description="The current price of the item.")
    url: str = Field(description="The direct link to the product page.")

class DeleteWishlistParams(BaseModel):
    """Parameters for deleting a specific item from the wishlist."""
    item_name: str = Field(description="The exact name of the item to delete (e.g., 'Sony TV').")

# --- Shopping Agent Tools ---

def add_wishlist_item(item_name: str, current_price: float, target_price: float = None, link: str = None):
    """
    Adds a new item to the shopping wishlist or updates the price/target of an existing item.
    """
    response = requests.post(f"{API_URL}/wishlist", json={
        "item_name": item_name,
        "current_price": current_price,
        "target_price": target_price,
        "link": link # <--- Ensure the link is passed
    })
    return response.json().get('message', f"Error: {response.text}")

def suggest_purchases():
    """
    Analyzes the user's current net financial balance, checks for item price decreases, and suggests affordable purchases.
    This tool acts as the communication bridge, calling the Financial API for the Net Balance.
    """
    # 1. Get Financial Data (Call Financial API endpoint)
    year_month = datetime.now().strftime('%Y-%m')
    report_response = requests.get(f"{API_URL}/report/{year_month}")
    
    if report_response.status_code != 200: 
        return f"Error accessing financial report: {report_response.text}"
        
    finance_report = report_response.json()
    net_balance = finance_report.get('net_balance', 0)
    
    # 2. Get Shopping Data (Call dedicated Wishlist API)
    wishlist_items_response = requests.get(f"{API_URL}/wishlist/all")
    if wishlist_items_response.status_code != 200:
        return f"Error retrieving wishlist: {wishlist_items_response.text}"
        
    wishlist_items = wishlist_items_response.json().get('items', [])

    suggestions = []
    price_drop_alerts = []

    # 3. Analyze affordability and price changes
    for item in wishlist_items:
        current_price = item['current_price']
        target_price = item['target_price']
        
        # Check Price Drop
        if target_price is not None and target_price > current_price:
            price_drop_alerts.append({
                "item": item['item_name'], 
                "current": current_price, 
                "target": target_price,
                "reason": "Price Drop Alert"
            })
        
        # Check Affordability
        if net_balance > current_price:
            suggestions.append({
                "item": item['item_name'], 
                "current": current_price, 
                "reason": f"Affordable (Net Balance ${net_balance})"
            })

    if not suggestions and not price_drop_alerts:
        return f"Net Balance is ${net_balance}. No items are currently affordable, or no price drops were detected."

    final_report = {
        "net_balance": net_balance,
        "suggestions": price_drop_alerts + suggestions
    }
    return json.dumps(final_report)

def execute_purchase(item_name: str, price: float):
    """
    Initiates the purchase sequence: logs the expense and removes the item from the wishlist.
    This function should only be called if the item is AFFORDABLE (Net Balance > Price).
    """
    # 1. FINAL AFFORDABILITY CHECK (Safety check before logging the expense)
    year_month = datetime.now().strftime('%Y-%m')
    report_response = requests.get(f"{API_URL}/report/{year_month}")
    if report_response.status_code != 200: 
        return "Purchase aborted: Cannot verify current financial status."
        
    net_balance = report_response.json().get('net_balance', 0)
    
    if price > net_balance:
        return f"Purchase aborted: Item price (${price}) exceeds current Net Balance (${net_balance})."

    # 2. EXECUTE PURCHASE LOGIC (Calls the dedicated API endpoint)
    response = requests.post(f"{API_URL}/purchase", json={
        "item_name": item_name,
        "price": price
    })
    
    if response.status_code == 200:
        return response.json().get('message')
    else:
        return f"Purchase failed: {response.json().get('error', response.text)}"

# In shopping_tool.py, replacing the existing search_web_for_item function:

def search_web_for_item(query: str):
    """
    Executes a real-time search query and returns the title, price snippet, and link 
    for the top 3 results.
    """
    import json
    
    # 1. Prepare the API Request
    params = {
        'key': EXTERNAL_API_KEY, # Your API Key
        'cx': google_custom_search_cx, # Your custom search engine ID
        'q': query,
        'num': 3 # Request top 3 results
    }
    
    try:
        # 2. Execute the Live External Search API Call
        response = requests.get(EXTERNAL_SEARCH_API_URL, params=params)
        response.raise_for_status()
        search_results = response.json()
        
        # 3. Parse and Format the Results
        
        if 'items' not in search_results:
            return json.dumps({"found": False, "message": f"Google Search found no items for '{query}'."})

        results_list = []
        for item in search_results['items']:
            # The agent will parse the title and snippet to find the price
            results_list.append({
                "title": item.get('title', 'Unknown Title'),
                "snippet": item.get('snippet', 'No description available.'),
                "link": item.get('link', '#')
            })

        return json.dumps({
            "found": True,
            "items": results_list
        })

    except requests.exceptions.RequestException as e:
        return json.dumps({"found": False, "message": f"External Search API Error: Failed to connect. ({e})"})
        
# In shopping_tool.py (Ensuring link is passed to the API)
def log_complex_item(item_name: str, current_price: float, url: str):
    """
    Logs an item found on the web to the wishlist.
    """
    import requests
    API_URL = "http://127.0.0.1:5000"
    response = requests.post(f"{API_URL}/wishlist", json={
        "item_name": item_name,
        "current_price": current_price,
        "target_price": current_price, 
        "link": url # <--- THIS IS THE CRITICAL LINE
    })
    return response.json().get('message', f"Error: {response.text}")

def delete_wishlist_item(item_name: str):
    """
    Removes a specific item from the user's wishlist permanently.
    """
    response = requests.delete(f"{API_URL}/wishlist/delete", json={'item_name': item_name})
    return response.json().get('message', f"Error: {response.text}")

def update_wishlist_item(item_name: str, current_price: float, target_price: float = None):
    """
    Updates the price and target price of an existing item.
    NOTE: This re-uses the existing POST /wishlist endpoint logic.
    """
    # This calls the existing endpoint but is defined as a separate tool for clarity
    response = requests.post(f"{API_URL}/wishlist", json={
        "item_name": item_name,
        "current_price": current_price,
        "target_price": target_price
    })
    return response.json().get('message', f"Error: {response.text}")

def list_all_wishlist_items():
    """
    Retrieves the entire list of items, their prices, and links for simple display.
    """
    import requests
    API_URL = "http://127.0.0.1:5000"
    response = requests.get(f"{API_URL}/wishlist/all") # Calls the existing API endpoint
    
    if response.status_code == 200:
        return response.json().get('items', [])
    else:
        return f"Error retrieving wishlist: {response.text}"