from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import openai, os, psycopg2
from typing import List, Dict, Any
import json 

# Load environment variables
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

# DB setup
try:
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=int(os.getenv("DB_PORT"))
    )
    cursor = conn.cursor()
    print("Database connection successful.")
except psycopg2.Error as e:
    print(f"Error connecting to the database: {e}")
    exit()

# FastAPI setup
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

class Question(BaseModel):
    query: str

class Product(BaseModel):
    id: int
    name: str
    description: str
    category: str
    brand: str
    price: float

@app.post("/ask")
def ask_product_question(data: Question):
    try:
        # Step 1: Use GPT to parse the user's query and extract parameters.
        prompt = f"""
You are an e-commerce query parser. The user will ask a question about products. Your task is to extract the following information and format it as a JSON object:
- 'search_term': A concise phrase for a vector search, containing only the core product or item. For example, for "show me running shoes from Nike under 100", the search_term should be "running shoes". Use a blank string if the query is nonsensical or only contains filters (e.g., "show me products under 100").
- 'product_name': The specific name of a product mentioned. Use null if not specified.
- 'brand': The brand name mentioned (e.g., "Adidas", "Nike"). Use null if not specified.
- 'category': The product category (e.g., "Sports", "Electronics"). Use the correct category name regardless of singular or plural form in the user query. For "toy", use "Toys". Use null if not specified.
- 'min_price': The minimum price as an integer or float. Use null if not specified.
- 'max_price': The maximum price as an integer or float. Use null if not specified.

User question: "{data.query}"

JSON Response:
        """
        completion = openai.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You parse customer questions into structured JSON data for an e-commerce search engine."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        # Step 2: Parse the JSON response from GPT using json.loads()
        query_params_string = completion.choices[0].message.content.strip()
        parsed_params = json.loads(query_params_string)
        
        search_term = parsed_params.get('search_term')
        product_name_filter = parsed_params.get('product_name')
        brand_filter = parsed_params.get('brand')
        category_filter = parsed_params.get('category')
        min_price_filter = parsed_params.get('min_price')
        max_price_filter = parsed_params.get('max_price')

        print(f"Parsed parameters: {parsed_params}")
        
        # New Failsafe Check: If no meaningful search terms or filters exist, return an empty list.
        if not search_term and not product_name_filter and not brand_filter and not category_filter and min_price_filter is None and max_price_filter is None:
            return {
                "query": data.query,
                "parsed_parameters": parsed_params,
                "results": []
            }

        # Step 3: Conditional Embedding Generation and Query Building
        query_params_list = []
        embedding = None
        
        # Generate embedding only if a meaningful search term exists and no specific product name is being searched for
        if search_term and len(search_term.strip()) > 2 and not product_name_filter:
            emb = openai.embeddings.create(
                input=search_term,
                model="text-embedding-3-large"
            )
            embedding = "[" + ",".join(map(str, emb.data[0].embedding)) + "]"
            query_params_list.append(embedding)

        # Build the SELECT clause dynamically
        select_clause = "SELECT id, name, description, category, brand, price"
        if embedding:
            select_clause += ", embedding <-> %s::vector AS distance"
        
        sql_query_parts = [select_clause, "FROM products WHERE 1=1"]
        
        # Add product_name filter
        if product_name_filter:
            sql_query_parts.append(" AND LOWER(name) LIKE %s ")
            query_params_list.append(f"%{product_name_filter.lower()}%")
        
        if brand_filter:
            sql_query_parts.append(" AND LOWER(brand) = LOWER(%s) ")
            query_params_list.append(brand_filter)
        
        if category_filter:
            sql_query_parts.append(" AND LOWER(category) = LOWER(%s) ")
            query_params_list.append(category_filter)
            
        if min_price_filter is not None:
            sql_query_parts.append(" AND price >= %s ")
            query_params_list.append(min_price_filter)
            
        if max_price_filter is not None:
            sql_query_parts.append(" AND price <= %s ")
            query_params_list.append(max_price_filter)

        # Build the final query and order clause
        final_query = " ".join(sql_query_parts)
        if embedding:
            final_query += " ORDER BY distance"
        
        final_query += " LIMIT 50;"
        
        print("Final SQL Query:", final_query)
        # print("Query Params:", query_params_list)

        # Step 4: Execute the dynamic SQL query
        conn_request = psycopg2.connect(
            host=os.getenv("DB_HOST"),
            database=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            port=int(os.getenv("DB_PORT"))
        )
        cursor_request = conn_request.cursor()
        
        cursor_request.execute(final_query, tuple(query_params_list))
        rows = cursor_request.fetchall()
        
        cursor_request.close()
        conn_request.close()
        
        # Step 5: Format results without relevance threshold
        results = []
        for row in rows:
            results.append({
                "id": row[0],
                "name": row[1],
                "description": row[2],
                "category": row[3],
                "brand": row[4],
                "price": row[5]
            })

        return {
            "query": data.query,
            "parsed_parameters": parsed_params,
            "results": results
        }

    except Exception as e:
        print(f"An error occurred during the API request: {e}")
        return {"error": "An internal server error occurred."}