import os
import psycopg2
from tabulate import tabulate

def query_products():
    # Configuration from Environment Variables
    db_config = {
        "dbname": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT", "5432")
    }

    conn = None
    try:
        print(f"Connecting to database at {db_config['host']}...")
        conn = psycopg2.connect(**db_config, sslmode='require')
        cur = conn.cursor()

        # Execute the query (fetching everything)
        query = "SELECT * FROM products;"
        cur.execute(query)
        rows = cur.fetchall()
        
        # Get column names
        headers = [desc[0] for desc in cur.description]

        print("\n" + "="*30)
        print("   DATABASE QUERY RESULTS")
        print("="*30)
        
        if rows:
            # --- LIMIT IN PRINT ---
            # Slice the list to only show the first 10
            print(tabulate(rows[:10], headers=headers, tablefmt="grid"))
            
            print(f"\nShowing 10 of {len(rows)} total rows found.")
        else:
            print("The 'products' table is currently empty.")

    except Exception as e:
        print(f"Query failed: {e}")
        exit(1)
    finally:
        if conn:
            cur.close()
            conn.close()

if __name__ == "__main__":
    query_products()
