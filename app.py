from flask import Flask, request, jsonify
import sqlite3
from datetime import datetime

app = Flask(__name__)
DATABASE_NAME = 'finance.db'

def get_db_connection():
    """Helper function to create and return a database connection."""
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row # Allows accessing columns by name
    return conn

# --- NEW ENDPOINT: LOG INCOME ---
@app.route('/income', methods=['POST'])
def add_income():
    data = request.get_json()
    if 'amount' not in data:
        return jsonify({"error": "Missing income amount"}), 400
    
    date_str = data.get('date_received', datetime.now().strftime('%Y-%m-%d'))
    source_name = data.get('source', 'Unspecified').strip().title()
    
    conn = get_db_connection()
    try:
        conn.execute(
            """INSERT INTO income (date_received, amount, source) 
               VALUES (?, ?, ?)""",
            (date_str, data['amount'], source_name)
        )
        conn.commit()
        return jsonify({"message": f"Income of ${data['amount']} from {source_name} logged."}), 201
    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- NEW ENDPOINT: QUERY INCOME SOURCE ---
@app.route('/income/query', methods=['GET'])
def query_income_source():
    # Use request.args.get() for GET requests
    keyword = request.args.get('keyword') 
    
    if not keyword:
        return jsonify({"error": "Missing search keyword."}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Search the income table by source name
        # We use LIKE to find partial matches (e.g., 'sal' finds 'Salary')
        cursor.execute(
            """SELECT amount, date_received, source 
               FROM income 
               WHERE source LIKE ? 
               ORDER BY date_received DESC 
               LIMIT 5""",
            (f'%{keyword}%',)
        )
        
        results = [dict(row) for row in cursor.fetchall()]

        if not results:
            return jsonify({"message": f"No income found matching '{keyword}'."}), 404
        
        return jsonify({"results": results}), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- NEW ENDPOINT: UPDATE INCOME AMOUNT ---
@app.route('/income/update', methods=['PUT'])
def update_income_amount():
    data = request.get_json()
    keyword = data.get('keyword') # e.g., "Salary"
    new_amount = data.get('new_amount')
    
    if not keyword or new_amount is None:
        return jsonify({"error": "Missing keyword (source) or new_amount"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. Find the ID of the most recent income transaction matching the keyword (source)
        cursor.execute(
            """SELECT id FROM income 
               WHERE source = ? 
               ORDER BY date_received DESC 
               LIMIT 1""",
            (keyword,)
        )
        result = cursor.fetchone()

        if result is None:
            return jsonify({"message": f"No recent income transaction found matching source '{keyword}'."}), 404
        
        transaction_id = result['id']

        # 2. Update the amount
        cursor.execute(
            """UPDATE income 
               SET amount = ? 
               WHERE id = ?""",
            (new_amount, transaction_id)
        )
        conn.commit()
        return jsonify({"message": f"Income transaction ID {transaction_id} (Source: {keyword}) amount updated to {new_amount}."}), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- API ENDPOINT 1: LOG NEW EXPENSE (POST /expense) ---
@app.route('/expense', methods=['POST'])
def add_expense():
    """Handles new expense logging AND auto-creates categories."""
    data = request.get_json()

    # Basic input validation
    if 'amount' not in data or 'category' not in data:
        return jsonify({"error": "Missing amount or category"}), 400
    
    # Use today's date if none provided
    date_str = data.get('date_recorded', datetime.now().strftime('%Y-%m-%d'))
    category_name = data['category'].strip().title() # Clean up the name (e.g., "food" -> "Food")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. AUTO-CREATE CATEGORY: Try to insert the category into budget_limits
        # If it exists, this line is ignored. If it's new, it's added with a $0 limit.
        cursor.execute(
            "INSERT OR IGNORE INTO budget_limits (category, monthly_limit) VALUES (?, 0)",
            (category_name,)
        )

        # 2. LOG THE EXPENSE
        cursor.execute(
            """INSERT INTO transactions 
               (date_recorded, amount, category, description, is_paid) 
               VALUES (?, ?, ?, ?, ?)""",
            (date_str, data['amount'], category_name, data.get('description', ''), 1)
        )
        conn.commit()
        return jsonify({
            "message": f"Expense logged for '{category_name}'. (New category created if it didn't exist)", 
            "id": cursor.lastrowid
        }), 201
        
    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- API ENDPOINT 2: MARK AS PAID (PUT /expense/paid) ---
@app.route('/expense/paid', methods=['PUT'])
def mark_as_paid():
    """Handles updating a planned expense to paid based on a description."""
    data = request.get_json()
    description_keyword = data.get('keyword') # e.g., "Rent"

    if not description_keyword:
        return jsonify({"error": "Missing keyword for transaction update."}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Find the most recent planned transaction matching the keyword
        cursor.execute(
            """SELECT id FROM transactions 
               WHERE is_paid = 0 AND description LIKE ? 
               ORDER BY date_recorded DESC 
               LIMIT 1""",
            (f'%{description_keyword}%',)
        )
        result = cursor.fetchone()

        if result is None:
            return jsonify({"message": f"No unpaid transaction found matching '{description_keyword}'."}), 404
        
        transaction_id = result['id']

        # Update the transaction status
        cursor.execute(
            """UPDATE transactions 
               SET is_paid = 1, date_recorded = ? 
               WHERE id = ?""",
            (datetime.now().strftime('%Y-%m-%d'), transaction_id)
        )
        conn.commit()
        return jsonify({"message": f"Transaction ID {transaction_id} marked as Paid."}), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()


# --- API ENDPOINT 3: MONTHLY REPORT (GET /report/<year_month>) ---
@app.route('/report/<year_month>', methods=['GET'])
def get_monthly_report(year_month):
    """Generates a summary report including Total Income and Net Balance."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. Calculate TOTAL SPENT for the month
        cursor.execute(
            """SELECT SUM(amount) as total_spent 
               FROM transactions 
               WHERE date_recorded LIKE ? AND is_paid = 1""",
            (f'{year_month}%',)
        )
        total_spent = cursor.fetchone()['total_spent'] or 0.0

        # 2. Calculate TOTAL INCOME for the month
        cursor.execute(
            """SELECT SUM(amount) as total_income 
               FROM income 
               WHERE date_received LIKE ? AND is_received = 1""",
            (f'{year_month}%',)
        )
        total_income = cursor.fetchone()['total_income'] or 0.0
        
        # 3. Calculate breakdown per category (for the budget section)
        cursor.execute(
            """SELECT category, SUM(amount) as spent 
               FROM transactions 
               WHERE date_recorded LIKE ? AND is_paid = 1 
               GROUP BY category""",
            (f'{year_month}%',)
        )
        spent_data = {row['category']: row['spent'] for row in cursor.fetchall()}

        # 4. Get budget limits
        cursor.execute("SELECT category, monthly_limit FROM budget_limits")
        budget_data = {row['category']: row['monthly_limit'] for row in cursor.fetchall()}

        # 5. Compile final report
        report = {
            "month": year_month,
            "total_income": total_income,
            "total_spent": total_spent,
            "net_balance": total_income - total_spent, # The amount remaining/deficit
            "categories": []
        }
        
        # Add budget details (for the itemized breakdown)
        for category, limit in budget_data.items():
            spent = spent_data.get(category, 0.0)
            report['categories'].append({
                "category": category,
                "budget_limit": limit,
                "actual_spent": spent,
                "remaining": limit - spent
            })

        return jsonify(report), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- API ENDPOINT 4: UPDATE EXPENSE AMOUNT (PUT /expense/update) ---
@app.route('/expense/update', methods=['PUT'])
def update_expense_amount():
    data = request.get_json()
    keyword = data.get('keyword') # e.g., "House Loan"
    new_amount = data.get('new_amount')
    
    if not keyword or new_amount is None:
        return jsonify({"error": "Missing keyword or new_amount"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Find the ID of the most recent transaction matching the keyword (best guess)
        cursor.execute(
            """SELECT id FROM transactions 
               WHERE category = ? 
               ORDER BY date_recorded DESC 
               LIMIT 1""",
            (keyword,)
        )
        result = cursor.fetchone()

        if result is None:
            return jsonify({"message": f"No recent transaction found matching '{keyword}'."}), 404
        
        transaction_id = result['id']

        # Update the amount
        cursor.execute(
            """UPDATE transactions 
               SET amount = ? 
               WHERE id = ?""",
            (new_amount, transaction_id)
        )
        conn.commit()
        return jsonify({"message": f"Transaction ID {transaction_id} (Category: {keyword}) amount updated to {new_amount}."}), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- NEW ENDPOINT: ADD/UPDATE WISHLIST ITEM ---
@app.route('/wishlist', methods=['POST'])
def add_or_update_wishlist():
    data = request.get_json()
    item = data.get('item_name')
    price = data.get('current_price')
    target = data.get('target_price', price) 
    link_url = data.get('link') # <-- NEW: Capture the link

    if not item or price is None:
        return jsonify({"error": "Missing item name or price."}), 400

    conn = get_db_connection()
    try:
        # The SQL INSERT OR REPLACE statement must now include the 'link' column
        conn.execute(
            """INSERT OR REPLACE INTO wishlist 
               (item_name, target_price, current_price, link, last_checked) 
               VALUES (?, ?, ?, ?, ?)""",
            (item, target, price, link_url, datetime.now().strftime('%Y-%m-%d')) # <-- link_url added
        )
        conn.commit()
        return jsonify({"message": f"Wishlist item '{item}' saved/updated with price ${price} and link."}), 201
    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"}), 500
    finally:
        conn.close()

# --- NEW ENDPOINT: DELETE WISHLIST ITEM (DELETE /wishlist/delete) ---
@app.route('/wishlist/delete', methods=['DELETE'])
def delete_wishlist_item():
    data = request.get_json()
    item_name = data.get('item_name')

    if not item_name:
        return jsonify({"error": "Missing item name for deletion."}), 400

    conn = get_db_connection()
    try:
        # Delete the item based on its unique name
        cursor = conn.execute(
            "DELETE FROM wishlist WHERE item_name = ?",
            (item_name,)
        )
        conn.commit()
        
        if cursor.rowcount == 0:
            return jsonify({"message": f"Item '{item_name}' not found."}), 404
            
        return jsonify({"message": f"Item '{item_name}' successfully deleted from wishlist."}), 200

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error during deletion: {e}"}), 500
    finally:
        conn.close()

# --- REPLACED ENDPOINT: GET ALL WISHLIST ITEMS ---
@app.route('/wishlist/all', methods=['GET'])
def get_all_wishlist_items_api():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # The SELECT statement must now include 'link'
    cursor.execute("SELECT item_name, target_price, current_price, link FROM wishlist ORDER BY current_price DESC")
    
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({"items": results}), 200

@app.route('/purchase', methods=['POST'])
def log_and_delete_purchase():
    data = request.get_json()
    item_name = data.get('item_name')
    price = data.get('price')

    if not item_name or price is None:
        return jsonify({"error": "Missing item name or purchase price."}), 400

    conn = get_db_connection()
    try:
        # 1. LOG THE EXPENSE (Financial Agent Action) - CORRECTED SQL
        conn.execute(
            # NOW SPECIFYING ALL 5 COLUMNS: date, amount, category, description, is_paid
            """INSERT INTO transactions 
               (date_recorded, amount, category, description, is_paid) 
               VALUES (?, ?, ?, ?, ?)""",
            # Supplying the 5 corresponding values
            (datetime.now().strftime('%Y-%m-%d'), price, 'Shopping', f"Purchased: {item_name}", 1)
        )
        
        # 2. REMOVE FROM WISHLIST (Shopping Agent Action)
        # Use .strip() to clean up any invisible whitespace that might cause the DELETE to fail
        cursor = conn.execute(
            "DELETE FROM wishlist WHERE item_name = ?",
            (item_name.strip(),) 
        )
        
        conn.commit()
        
        if cursor.rowcount == 0:
            return jsonify({"message": f"SUCCESS: Expense logged. Note: Item '{item_name}' was not found in wishlist for deletion (perhaps already deleted?)."}), 200

        return jsonify({"message": f"SUCCESS: Item '{item_name}' purchased and logged as a ${price} expense under the 'Shopping' category. Item removed from wishlist."}), 200

    except sqlite3.Error as e:
        # Log the specific error for debugging
        print(f"\nFATAL PURCHASE ERROR: {e}\n") 
        conn.rollback() # Undo the changes if the SQL failed
        return jsonify({"error": "Transaction failed. Database integrity error."}), 500
    finally:
        conn.close()

if __name__ == '__main__':
    # You will need to host this file and run it using a production server (like Gunicorn)
    # but for local testing, run this:
    app.run(debug=True, port=5000)