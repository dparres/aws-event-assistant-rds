import os
import json
import psycopg2
from psycopg2.extras import execute_values
from huggingface_hub import hf_hub_download, list_repo_files
from tqdm import tqdm

# Configuration from Environment Variables
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
REPO_ID = "datania/mercadona-catalog"


def get_db_connection():
    print(f"Attempting to connect to host: {DB_HOST}")
    return psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        sslmode='require'  # Essential for connecting to AWS from outside the VPC
    )

def sync_from_hf_to_db():
    conn = None
    try:
        # 1. Get file list from Hugging Face
        print(f"Connecting to {REPO_ID}...")
        all_files = list_repo_files(REPO_ID, repo_type="dataset")
        product_files = [f for f in all_files if f.startswith("products/") and f.endswith(".json")]
        
        print(f"Found {len(product_files)} products. Starting download and parsing...")

        product_list = []
        
        # 2. Download and Parse
        # product_files = product_files[:500]  # --- OPTIONAL: Limit for testing, remove to process all products
        for file_path in tqdm(product_files, desc="Processing Products"):
            local_path = hf_hub_download(repo_id=REPO_ID, filename=file_path, repo_type="dataset")
            
            with open(local_path, 'r', encoding='utf-8') as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    continue # Skip files that aren't valid JSON

                # CRITICAL: Skip the file if it has no ID
                p_id = data.get("id")
                if not p_id:
                    continue 

                # Mapping with defaults
                # .get("key") or {} ensures that if the key is None, we still get an empty dict
                details = data.get("details") or {}
                nutrition = data.get("nutrition_information") or {}
                price_info = data.get("price_instructions") or {}

                product_list.append((
                    str(p_id), # Ensure ID is a string
                    data.get("display_name"),
                    details.get("legal_name"),
                    data.get("brand"),
                    price_info.get("unit_price"),
                    data.get("thumbnail"),
                    nutrition.get("allergens"),
                    nutrition.get("ingredients"),
                    data.get("share_url")
                ))

        if not product_list:
            print("No valid products found to insert. Check JSON structure.")
            return

        # 3. Database Operations
        conn = get_db_connection()
        cur = conn.cursor()
        
        print(f"Refreshing 'products' table and inserting {len(product_list)} items...")
        cur.execute("DROP TABLE IF EXISTS products;")
        cur.execute("""
            CREATE TABLE products (
                id VARCHAR(50) PRIMARY KEY,
                display_name TEXT,
                legal_name TEXT,
                brand VARCHAR(255),
                unit_price DECIMAL(10, 2),
                thumbnail TEXT,
                allergens TEXT,
                ingredients TEXT,
                share_url TEXT
            );
        """)

        insert_query = """
            INSERT INTO products (id, display_name, legal_name, brand, unit_price, thumbnail, allergens, ingredients, share_url)
            VALUES %s
        """
        execute_values(cur, insert_query, product_list)
        
        conn.commit()
        print("Catalog sync completed successfully.")

    except Exception as e:
        print(f"Error during sync: {e}")
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    sync_from_hf_to_db()
