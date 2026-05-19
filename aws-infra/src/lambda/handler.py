import os
import json
import boto3
import psycopg
from psycopg.rows import dict_row

_DB_CREDS = None

def get_db_credentials():
    global _DB_CREDS
    if _DB_CREDS is None:
        client = boto3.client('secretsmanager')
        response = client.get_secret_value(SecretId=os.environ['DB_SECRET_ARN'])
        _DB_CREDS = json.loads(response['SecretString'])
    return _DB_CREDS

def lambda_handler(event, context):
    params = event.get('queryStringParameters') or {}
    product_names = event.get('product_names') or params.get('product_names')

    if not product_names:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "is required: product_names"})
        }

    if isinstance(product_names, str):
        product_names = [p.strip() for p in product_names.split(',')]

    creds = get_db_credentials()
    conn_str = (
        f"host={os.environ['DB_PROXY_ENDPOINT']} "
        f"dbname={os.environ['DB_NAME']} "
        f"user={creds['username']} "
        f"password={creds['password']} "
        f"sslmode=require"
    )

    final_results = {}

    try:
        with psycopg.connect(conn_str, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                # 1. Ensure the extension is enabled for this session
                cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
                
                # 2. Set a similarity threshold (0.3 is standard, lower is looser)
                cur.execute("SET pg_trgm.similarity_threshold = 0.2;")

                # The Hybrid Query:
                # - to_tsvector/plainto_tsquery handles word swapping
                # - similarity() handles extra words (gourmet) and typos
                sql = """
                    SELECT 
                        id, 
                        display_name, 
                        legal_name, 
                        unit_price,
                        similarity(display_name, %s) as rank_score
                    FROM products 
                    WHERE 
                        -- Logic A: All/most words match regardless of order
                        to_tsvector('spanish', coalesce(display_name, '') || ' ' || coalesce(legal_name, '')) 
                        @@ plainto_tsquery('spanish', %s)
                        
                        -- Logic B: The strings are visually similar (fuzzy match)
                        OR display_name %% %s 
                        OR legal_name %% %s
                    ORDER BY rank_score DESC, unit_price DESC
                    LIMIT 3;
                """
                
                for name in product_names:
                    # We pass the 'name' 4 times to fill the %s placeholders
                    cur.execute(sql, (name, name, name, name))
                    final_results[name] = cur.fetchall()
                
                return {
                    "statusCode": 200,
                    "headers": {"Content-Type": "application/json"},
                    "body": json.dumps({
                        "requested_count": len(product_names),
                        "results": final_results
                    }, default=str)
                }

    except Exception as e:
        print(f"Error: {e}")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": f"Error interno en la búsqueda: {str(e)}"})
        }
