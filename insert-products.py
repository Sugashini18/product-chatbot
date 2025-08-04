import os
import json
import openai
import psycopg2
from dotenv import load_dotenv
import time

# Load .env
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

# PostgreSQL connect
conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    database=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    port=int(os.getenv("DB_PORT"))
)
cursor = conn.cursor()

# ✅ Step 1: Drop and recreate products table with embedding
# cursor.execute("DROP TABLE IF EXISTS products;")
# cursor.execute("""
#     CREATE TABLE products (
#         id SERIAL PRIMARY KEY,
#         name TEXT,
#         description TEXT,
#         category TEXT,
#         brand TEXT,
#         price NUMERIC,
#         embedding VECTOR(3072)
#     );
# """)
# conn.commit()
print("✅ Table created")

# ✅ Step 2: Load product data
with open("products.json", "r", encoding="utf-8") as f:
    products = json.load(f)[500:700]  # You can change to 500 if needed

# ✅ Step 3: Insert with embeddings using combined fields
batch_size = 50
retry_limit = 3

for i, product in enumerate(products):
    name = product.get("name", f"Product {i+1}")
    description = product.get("description", "")
    category = product.get("category", "")
    brand = product.get("brand", "")
    price = product.get("price", 0.0)

    embedding_input = f"{name}. {description}. Category: {category}. Brand: {brand}"

    for attempt in range(retry_limit):
        try:
            response = openai.embeddings.create(
                input=embedding_input,
                model="text-embedding-3-large"
            )
            embedding = response.data[0].embedding

            cursor.execute(
                "INSERT INTO products (name, description, category, brand, price, embedding) VALUES (%s, %s, %s, %s, %s, %s)",
                (name, description, category, brand, price, embedding)
            )
            print(f"✅ Inserted: {name} ({i+1}/{len(products)})")
            break

        except Exception as e:
            print(f"❌ Error at {name} ({i+1}): {e}")
            time.sleep(2)
            if attempt == retry_limit - 1:
                print(f"⚠️ Skipping {name} after {retry_limit} failed attempts.")

    if (i + 1) % batch_size == 0:
        conn.commit()
        print(f"🗂️ Committed batch up to {i+1}")

conn.commit()
cursor.close()
conn.close()
print("🎉 All products processed.")

