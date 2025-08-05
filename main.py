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

# DB setup (unchanged)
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

# FastAPI setup (unchanged)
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
    last_results: List[Dict[str, Any]] = [] # New field to pass previous results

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
        # 1 -> Use GPT to determine intent (search vs. detail) and parse parameters
        prompt = f"""
You are an e-commerce chatbot assistant. The user will ask a question. Your primary task is to identify the user's intent and extract any relevant parameters.

The user's intent can be one of two types:
1. 'search': The user is looking for a product or a list of products. Extract search parameters like search_term, brand, category, min_price, and max_price.
2. 'detail': The user is asking for more information about a specific product. Extract the product's name.

User's Query: "{data.query}"
Last Search Results: {json.dumps(data.last_results)} (This is the list of products from the previous query. Use it to identify if the user is asking about a product from this list, e.g., "the first product" or by a product name).

Provide your response as a JSON object with the following structure:
- 'intent': Either 'search' or 'detail'.
- 'parameters': An object containing the extracted details.
  - If intent is 'search':
    - 'search_term': A concise phrase for a vector search, containing only the core product or item. For example, for "show me running shoes from Nike under 100", the search_term should be "running shoes". Use a blank string if the query is nonsensical or only contains filters (e.g., "show me products under 100").
    - 'product_name': The specific name of a product mentioned. Use null if not specified.
    - 'brand':The brand name mentioned (e.g., "Adidas", "Nike"). Use null if not specified.
    - 'category': The product category (e.g., "Sports", "Electronics"). Use the correct category name regardless of singular or plural form in the user query. For "toy", use "Toys". Use null if not specified.
    - 'min_price': The minimum price as an integer or float. Use null if not specified.
    - 'max_price': The maximum price as an integer or float. Use null if not specified.
  - If intent is 'detail':
    - 'product_name': The specific product name the user is asking about.
    - 'index': The index (starting from 0) if the user refers to the product by its position (e.g., "first product"). Use null if not specified.

JSON Response:
"""
        completion = openai.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You parse customer questions into structured JSON data."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        parsed_response_string = completion.choices[0].message.content.strip()
        parsed_data = json.loads(parsed_response_string)
        
        print(f"Parsed GPT response: {parsed_data}")

        # 2 -> Handle different intents
        intent = parsed_data.get('intent')

        if intent == 'detail':
            # Handle 'detail' intent
            product_name = parsed_data['parameters'].get('product_name')
            index = parsed_data['parameters'].get('index')
            
            product_to_find = None
            if index is not None and len(data.last_results) > index:
                product_to_find = data.last_results[index]
            elif product_name:
                for p in data.last_results:
                    if product_name.lower() in p['name'].lower():
                        product_to_find = p
                        break
            
            if product_to_find:
                # Retrieve the full description from the database
                cursor.execute("SELECT description FROM products WHERE id = %s", (product_to_find['id'],))
                description = cursor.fetchone()
                
                if description:
                    return {
                        "query": data.query,
                        "intent": "detail",
                        "product_details": {
                            "name": product_to_find['name'],
                            "description": description[0]
                        }
                    }
            
            # If no product found for detail query
            return {
                "query": data.query,
                "intent": "detail",
                "product_details": None
            }

        else: # Assumed intent is 'search' or fall-through
            # Your original search logic
            # ... (the rest of your original `/ask` endpoint code remains here)
            # You will need to indent this part correctly
            
            parsed_params = parsed_data.get('parameters', {})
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

        # 3-> Conditional Embedding Generation and Query Building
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
        
        final_query += " LIMIT 20;"
        
        print("Final SQL Query:", final_query)

        # 4-> Execute the dynamic SQL query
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
        
        # 5-> Format results without relevance threshold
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
                "intent": "search",
                "parsed_parameters": parsed_params,
                "results": results
            }

    except Exception as e:
        print(f"An error occurred during the API request: {e}")
        return {"error": "An internal server error occurred."}