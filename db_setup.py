import sqlite3

DATABASE_NAME = 'finance.db'

def setup_database():
    """Connects to the database and creates the necessary tables."""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    # 1. Create the Transactions Table (for logging expenses)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_recorded TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            is_paid INTEGER NOT NULL DEFAULT 1 -- 1=Paid, 0=Planned
        );
    """)

    # 2. Create the Budget Limits Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budget_limits (
            category TEXT PRIMARY KEY,
            monthly_limit REAL NOT NULL
        );
    """)
    
    # Optional: Insert initial budget limits
    initial_budgets = [
        ('Rent', 1200.00),
        ('Groceries', 400.00),
        ('Bills', 250.00),
        ('Entertainment', 150.00),
    ]
    # This uses INSERT OR IGNORE to prevent errors if the categories already exist
    cursor.executemany("""
        INSERT OR IGNORE INTO budget_limits (category, monthly_limit) VALUES (?, ?)
    """, initial_budgets)

    conn.commit()
    conn.close()
    print(f"Database '{DATABASE_NAME}' and tables created/initialized successfully.")

if __name__ == '__main__':
    setup_database()