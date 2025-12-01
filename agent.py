import os
import json
from datetime import datetime
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load environment variables from .env
load_dotenv()
# Get API key from environment
api_key = os.getenv("GEMINI_API_KEY")

# Update the import path if financial_tool.py is in a subdirectory, e.g., 'tools/financial_tool.py'
# from tools.financial_tool import log_expense_to_db, update_transaction_status, generate_monthly_report

# If financial_tool.py is in the same directory, ensure the file exists and use:
from finacial_tool import log_expense_to_db, log_income_to_db, query_income_source, update_expense_amount, update_income_amount, update_transaction_status, generate_monthly_report
from shopping_tool import execute_purchase, search_web_for_item, log_complex_item, suggest_purchases, add_wishlist_item, delete_wishlist_item, update_wishlist_item, list_all_wishlist_items
# Ensure your GEMINI_API_KEY is set as an environment variable
client = genai.Client(api_key=api_key)

# List of all available functions for Gemini to use
FINANCE_TOOLS = [
    log_expense_to_db, 
    update_expense_amount,
    update_transaction_status, 
    generate_monthly_report,
    log_income_to_db,
    update_income_amount,
    query_income_source
]

SHOPPING_TOOLS = [
    add_wishlist_item,
    suggest_purchases,
    search_web_for_item, # <--- NEW
    log_complex_item,  
    execute_purchase,
    delete_wishlist_item,
    update_wishlist_item, 
    list_all_wishlist_items  # <--- NEW
]

def run_agent(user_prompt: str):
    
    # 1. Intent Detection: Determine which agent is needed
    prompt_lower = user_prompt.lower()
    active_tools = []
    system_role = "" # Initialize variables to ensure scope is available later

    # --- Shopping Agent Intent Check ---
    if any(k in prompt_lower for k in ["buy", "wishlist", "afford", "price", "suggestion", "dress", "search","like","want","link","shopping agent","add to wishlist","show wishlist","list all"]):
        active_tools = SHOPPING_TOOLS
        
        # Define the Shopping Agent's personality and instructions
        system_role = (
            "You are the **Active Shopping Agent**. Your job is to manage the user's shopping requests. "
           " **PRIORITY 1: LISTING.** If the user asks to 'list all' or 'show wishlist', you MUST call the `list_all_wishlist_items` tool. "
            "**PRIORITY 2: WISH LIST MANIPULATION.** If the user provides a URL or explicitly says 'add to wishlist', you MUST call the `add_wishlist_item` tool. "
            "**PRIORITY 3: AFFORDABILITY CHECK.** If the user uses the word 'buy', 'afford', or asks for a 'suggestion', you MUST check the wishlist first and see if any related items exists if exists then call the `suggest_purchases` tool immediately to check the Net Balance and if does not exists then proceed to Step 2 below. "
            "1. **Wishlist Check (Priority):** For *any* request related to finding an item, checking its status, or getting suggestions, you MUST first call the `suggest_purchases` tool.\n"
            "   - Analyze the output of `suggest_purchases`. If the user's requested item is found in the current wishlist, provide its details (price, status) immediately, and DO NOT proceed to the web search.\n"
            "   - If the requested item is NOT found on the list, proceed to Step 2.\n"
            "2. **External Search Logic:** If the item is NOT found in the wishlist, you MUST call the `search_web_for_item` tool. When search results return, you MUST analyze the title and snippet of the top 3 results to extract the url,item name and price, present the options, and ask the user which item to log."
            "   - After a successful search, you MUST use the `log_complex_item` tool to add the item and its price to the user's wishlist immediately."
        )
    
    # --- Financial Agent Intent Check (Default) ---
    else:
        active_tools = FINANCE_TOOLS
        
       # Define the Financial Agent's personality and instructions
    
        system_role = (
        "You are a helpful and precise personal financial agent. "
        "Your task is to analyze user requests and decide which of the available 'Tools' "
        "(functions) to call to fulfill the request. "
        "Dynamic Categories: You can log expenses for ANY category. "
        "If the user says 'I paid for Skydiving', just use 'Skydiving' as the category. "
        "When generating a report, you MUST use the data from the report tool to state the "
        "**Total Income**, **Total Spent**, and the **Net Balance (Income - Spent)** "
        "before listing the category breakdown."
        "If the user asks for remaining funds, you MUST call 'generate_monthly_report' "
        "with the current month (YYYY-MM) as the parameter."
       )
    model = 'gemini-2.5-flash'
    
    # 2. First call: Send the user's prompt and the available tools
    response = client.models.generate_content(
        model=model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_role,
            tools=active_tools
        )
    )

    # 3. Process Tool Call (Unified Execution Logic)
    if response.function_calls:
        function_call = response.function_calls[0]
        func_name = function_call.name
        func_args = dict(function_call.args)
        
        print(f"🤖 Agent decided to call: {func_name} with arguments: {func_args}")

        # Map the function name to the actual Python function and execute it
        if func_name in globals():
            tool_function = globals()[func_name]
            tool_output = tool_function(**func_args)
        else:
            tool_output = f"Error: Function {func_name} not found in global scope."
            
        print(f"🛠️ Tool execution result: {tool_output}")
        
        # 4. Second call: Send the tool's output back to Gemini
        second_response = client.models.generate_content(
            model=model,
            contents=[
                user_prompt, 
                types.Part.from_function_response(
                    name=func_name,
                    response={"result": tool_output} 
                )
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_role,
                tools=active_tools
            )
        )
        return second_response.text

    else:
        # If no function call was made, return Gemini's text response
        return response.text
 

# --- THIS IS THE INTERACTIVE LOOP PART ---

if __name__ == '__main__':
    print("💰 --- PennyPilot your friendly financial & shopping assistant Started --- 💰")
    print("Type your expense (e.g., 'I paid $20 for lunch') or 'quit' to exit.")
    print("---------------------------------------------------------------")

    while True:
        # 1. Get input from you
        user_input = input("\nYou: ")
        
        # 2. Check if you want to quit
        if user_input.lower() in ['quit', 'exit']:
            print("Goodbye!")
            break
            
        # 3. Send to Gemini Agent
        try:
            response = run_agent(user_input)
            print(f"Agent: {response}")
        except Exception as e:
            print(f"An error occurred: {e}")