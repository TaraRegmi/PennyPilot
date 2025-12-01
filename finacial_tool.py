from pydantic import BaseModel, Field
from google import genai

# --- Pydantic Schemas for Function Parameters ---


class LogIncomeParams(BaseModel):
    """Parameters for logging a new income transaction."""
    amount: float = Field(description="The dollar amount of the income.")
    source: str = Field(description="The source of income (e.g., 'Salary', 'Bonus').")

class LogExpenseParams(BaseModel):
    """Parameters for logging a new expense transaction."""
    amount: float = Field(description="The dollar amount of the expense.")
    
    # WE REMOVED THE LIST OF VALID CATEGORIES. Now it accepts ANY string.
    category: str = Field(description="The category of the expense. If it's a new category (like 'Skydiving'), just type it, and the system will create it.")
    
    description: str = Field(description="A brief description or vendor name.")
    
class UpdateStatusParams(BaseModel):
    """Parameters for marking a planned transaction as paid."""
    keyword: str = Field(description="A unique keyword from the description (e.g., 'Rent') to identify the transaction to be marked as paid.")

class GetReportParams(BaseModel):
    """Parameters for generating a report."""
    year_month: str = Field(description="The month to report on in YYYY-MM format (e.g., '2025-11').")

class UpdateAmountParams(BaseModel):
    """Parameters for modifying the amount of a recent transaction."""
    keyword: str = Field(description="The category or unique keyword of the transaction to update (e.g., 'House Loan').")
    new_amount: float = Field(description="The new, correct dollar amount for this transaction.")

class UpdateIncomeParams(BaseModel):
    """Parameters for modifying the amount of a recent income transaction."""
    keyword: str = Field(description="The source of income to update (e.g., 'Salary').")
    new_amount: float = Field(description="The new, correct dollar amount for this income.")

class QueryIncomeParams(BaseModel):
    """Parameters for querying income transactions by source keyword."""
    keyword: str = Field(description="The source name or part of the name to search (e.g., 'salary', 'bonus').")

# --- Function Definitions for Gemini to call ---

def log_expense_to_db(amount: float, category: str, description: str):
    """
    Logs a new expense transaction to the database with a 'Paid' status.
    Called when the user states they paid for something.
    """
    # Replace this with a call to your Flask API: POST /expense
    import requests
    API_URL = "http://127.0.0.1:5000" # Replace with your live API URL
    response = requests.post(f"{API_URL}/expense", json={
        "amount": amount,
        "category": category,
        "description": description,
        "is_paid": 1 # 1=Paid
    })
    
    if response.status_code == 201:
        return f"Expense logged successfully. Transaction ID: {response.json().get('id')}"
    else:
        return f"Error logging expense: {response.text}"

def update_transaction_status(keyword: str):
    """
    Marks the most recent 'Planned' transaction matching the keyword as 'Paid'.
    Called when the user says they paid a bill or planned expense.
    """
    # Replace this with a call to your Flask API: PUT /expense/paid
    import requests
    API_URL = "http://127.0.0.1:5000" # Replace with your live API URL
    response = requests.put(f"{API_URL}/expense/paid", json={"keyword": keyword})
    
    return response.text

def generate_monthly_report(year_month: str = None):
    """
    Retrieves the detailed monthly spending report, showing total spent and remaining budget per category.
    Called when the user asks for a report, summary, or remaining budget.
    """
    # If the model does not supply a month (year_month is None), use the current month
    if year_month is None:
        year_month = datetime.now().strftime('%Y-%m')

    # Replace this with a call to your Flask API: GET /report/<year_month>
    import requests
    API_URL = "http://127.0.0.1:5000" # Replace with your live API URL
    response = requests.get(f"{API_URL}/report/{year_month}")
    
    if response.status_code == 200:
        return response.json()
    else:
        return f"Error generating report: {response.text}"
    
def log_income_to_db(amount: float, source: str):
    """
    Logs a new income transaction to the database.
    Called when the user states they received money.
    """
    import requests
    API_URL = "http://127.0.0.1:5000" # Ensure this matches your running API
    response = requests.post(f"{API_URL}/income", json={
        "amount": amount,
        "source": source
    })
    
    if response.status_code == 201:
        return f"Income logged successfully. {response.json().get('message')}"
    else:
        return f"Error logging income: {response.text}"

def update_expense_amount(keyword: str, new_amount: float):
    """
    Finds the most recent transaction matching the keyword and updates its amount.
    Called when the user corrects an expense amount (e.g., 'The rent was actually 1500').
    """
    import requests
    API_URL = "http://127.0.0.1:5000" 
    response = requests.put(f"{API_URL}/expense/update", json={"keyword": keyword, "new_amount": new_amount})
    
    if response.status_code == 200:
        return response.json().get('message')
    else:
        return f"Error updating transaction: {response.text}"   

def update_income_amount(keyword: str, new_amount: float):
    """
    Finds the most recent income transaction matching the source keyword and updates its amount.
    Called when the user corrects an income amount (e.g., 'My salary was actually 5000').
    """
    import requests
    API_URL = "http://127.0.0.1:5000" 
    response = requests.put(f"{API_URL}/income/update", json={"keyword": keyword, "new_amount": new_amount})
    
    if response.status_code == 200:
        return response.json().get('message')
    else:
        return f"Error updating income: {response.json().get('error', response.text)}" 

def query_income_source(keyword: str):
    """
    Finds and returns a list of recent income transactions matching a source keyword.
    Called when the user asks to see specific income entries (e.g., 'find my salary').
    """
    import requests
    API_URL = "http://127.0.0.1:5000" 
    # Must use params dictionary for a GET request
    response = requests.get(f"{API_URL}/income/query", params={"keyword": keyword})
    
    if response.status_code == 200:
        return response.json().get('results')
    else:
        # Pass the error from the API back to the model
        return f"Error querying income: {response.json().get('error', response.text)}"   