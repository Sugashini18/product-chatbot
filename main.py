from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import openai, os, psycopg2
from typing import List, Dict, Any, Optional
import json

# Load environment variables from .env file
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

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
    last_results: List[Dict[str, Any]] = []
    last_referenced_product: Optional[Dict[str, Any]] = None

class Product(BaseModel):
    id: int
    name: str
    description: str
    category: str
    brand: str
    price: float

# Helper function to create a new database connection
def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=int(os.getenv("DB_PORT"))
    )

def _find_product_in_context(params: Dict[str, Any], last_results: List[Dict[str, Any]], last_referenced_product: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Helper function to find a product based on a hierarchy of contexts.
    1. Direct index from the current query.
    2. Direct name from the current query.
    3. The last explicitly referenced product.
    4. The first product if a vague reference is used and there's only one in the last results.
    """
    product_name = params.get('product_name')
    index = params.get('index')
    
    # Priority 1: Use explicit index from current query
    if index is not None and len(last_results) > index:
        return last_results[index]

    # Priority 2: Use explicit product name from current query
    if product_name:
        for p in last_results:
            if product_name.lower() in p['name'].lower():
                return p
    
    # Priority 3: Use last_referenced_product if it exists and a vague reference is used
    normalized_query = params.get('query', '').lower()
    vague_references = ["same product", "it", "this", "that"]
    if any(ref_phrase in normalized_query for ref_phrase in vague_references) and last_referenced_product is not None:
        return last_referenced_product

    # Fallback (Priority 4): If no other reference, and only one item in last_results, use that one.
    if len(last_results) == 1 and any(ref_phrase in normalized_query for ref_phrase in vague_references):
        return last_results[0]
        
    return None

# ... (all imports and helper functions before this point remain the same) ...

@app.post("/ask")
def ask_product_question(data: Question):
    try:
        # ... (unchanged GPT prompt and parsing logic) ...
        prompt = f"""
You are an e-commerce chatbot assistant. The user will ask a question. Your primary task is to identify the user's intent and extract any relevant parameters.

The user's intent can be one of six types:
1. 'search': The user is looking for a product or a list of products. Extract search parameters like search_term, brand, category, min_price, and max_price.
2. 'detail': The user is asking for more information about a specific product. Extract the product's name.
3. 'compare': The user is asking to compare two or more specific products.
4. 'add_to_cart': The user wants to add a specific product to their shopping cart.
5. 'remove_from_cart': The user wants to remove a specific product or quantity from their shopping cart.
6. 'customer_service': The user is asking a general, non-product-related question (e.g., "what is your return policy?").

User's Query: "{data.query}"
Last Search Results: {json.dumps(data.last_results)} (This is the list of products from the previous query. Use this list to identify a product if the user refers to "the first product", "this product", "it", or by a product name.)
Last Referenced Product: {json.dumps(data.last_referenced_product)} (This is the specific product the user last explicitly interacted with or mentioned. This is the MOST IMPORTANT context for "same product" references.)

Provide your response as a JSON object with the following structure:
- 'intent': Either 'search', 'detail', 'compare', 'add_to_cart', 'remove_from_cart', or 'customer_service'.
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
 - If intent is 'compare':
   - 'products': An array of objects, where each object has a 'name' (string) or 'index' (int) to identify a product. The name or index must come from the user's query or the last search results. Use an empty array if no products are identifiable.
 - If intent is 'add_to_cart':
   - 'product_name': The specific product name the user wants to add. If the user refers to "the same product", "it", "this", or "that", and 'last_referenced_product' is not null, YOU MUST SET THIS TO THE 'name' OF 'last_referenced_product'. Otherwise, set to null.
   - 'index': The index (starting from 0) if the user refers to the product by its position. If the user refers to "the same product", "it", "this", or "that", and 'last_referenced_product' is not null, YOU MUST SET THIS TO THE 'index' (position in 'last_results') OF 'last_referenced_product'. Otherwise, set to null.
   - 'quantity': The quantity to add (default to 1 if not specified).
 - If intent is 'remove_from_cart':
   - 'product_name': The specific product name the user wants to remove. If the user refers to "the same product", "it", "this", or "that", and 'last_referenced_product' is not null, YOU MUST SET THIS TO THE 'name' OF 'last_referenced_product'. Otherwise, set to null.
   - 'index': The index (starting from 0) if the user refers to the product by its position. If the user refers to "the same product", "it", "this", or "that", and 'last_referenced_product' is not null, YOU MUST SET THIS TO THE 'index' (position in 'last_results') OF 'last_referenced_product'. Otherwise, set to null.
   - 'quantity': The quantity to remove (default to all if not specified, meaning remove the entire item from the cart).
 - If intent is 'customer_service':
   - 'question': The user's original query.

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

        if intent == 'add_to_cart':
            params = parsed_data['parameters']
            quantity = params.get('quantity', 1)
            
            product_to_add = _find_product_in_context(params, data.last_results, data.last_referenced_product)

            if product_to_add:
                conn = get_db_connection()
                cursor = conn.cursor()
                
                try:
                    cursor.execute("SELECT quantity FROM cart WHERE product_id = %s", (product_to_add['id'],))
                    row = cursor.fetchone()

                    if row:
                        new_quantity = row[0] + quantity
                        cursor.execute("UPDATE cart SET quantity = %s WHERE product_id = %s", (new_quantity, product_to_add['id']))
                    else:
                        cursor.execute("INSERT INTO cart (product_id, name, description, category, brand, price, quantity) VALUES (%s, %s, %s, %s, %s, %s, %s)", 
                                       (product_to_add['id'], product_to_add['name'], product_to_add['description'], 
                                        product_to_add['category'], product_to_add['brand'], product_to_add['price'], quantity))
                    
                    conn.commit()
                    return {
                        "query": data.query,
                        "intent": "add_to_cart",
                        "response_text": f"Added {quantity} x {product_to_add['name']} to your cart.",
                        "product_added": product_to_add
                    }
                except psycopg2.Error as e:
                    conn.rollback()
                    print(f"Database error on add_to_cart: {e}")
                    return {"error": "Failed to add item to cart due to a database error."}
                finally:
                    cursor.close()
                    conn.close()
            else:
                return {
                    "query": data.query,
                    "intent": "add_to_cart",
                    "response_text": "I couldn't find that product to add to your cart. Please specify a product from the last search results."
                }
        
        elif intent == 'remove_from_cart':
            params = parsed_data['parameters']
            quantity_to_remove = params.get('quantity')
    
            # 1. First, try to find the product using the provided context (last_results, last_referenced_product)
            product_to_remove = _find_product_in_context(params, data.last_results, data.last_referenced_product)

            # 2. If not found in context, try to find the product in the cart itself by name
            if product_to_remove is None:
                product_name_from_query = params.get('product_name')
                if product_name_from_query:
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    try:
                        # Search for the product directly in the cart table using a case-insensitive LIKE search
                        cursor.execute(
                            "SELECT product_id, name, description, category, brand, price FROM cart WHERE LOWER(name) LIKE %s LIMIT 1", 
                            (f"%{product_name_from_query.lower()}%",)
                        )
                        row = cursor.fetchone()
                        if row:
                            product_to_remove = {
                                "id": row[0],
                                "name": row[1],
                                "description": row[2],
                                "category": row[3],
                                "brand": row[4],
                                "price": row[5]
                            }
                    finally:
                        cursor.close()
                        conn.close()

            if product_to_remove:
                # Now that a product has been identified, proceed with the removal logic.
                conn = get_db_connection()
                cursor = conn.cursor()
        
                try:
                    cursor.execute("SELECT quantity FROM cart WHERE product_id = %s", (product_to_remove['id'],))
                    row = cursor.fetchone()

                    if row:
                        current_quantity = row[0]
                        if quantity_to_remove is None or quantity_to_remove >= current_quantity:
                            cursor.execute("DELETE FROM cart WHERE product_id = %s", (product_to_remove['id'],))
                            response_text = f"Removed all {product_to_remove['name']} from your cart."
                        else:
                            new_quantity = current_quantity - quantity_to_remove
                            cursor.execute("UPDATE cart SET quantity = %s WHERE product_id = %s", (new_quantity, product_to_remove['id']))
                            response_text = f"Removed {quantity_to_remove} x {product_to_remove['name']} from your cart. Remaining: {new_quantity}."
                
                        conn.commit()
                        return {
                            "query": data.query,
                            "intent": "remove_from_cart",
                            "response_text": response_text
                        }
                    else:
                        return {
                            "query": data.query,
                            "intent": "remove_from_cart",
                            "response_text": f"{product_to_remove['name']} is not in your cart."
                        }
                except psycopg2.Error as e:
                    conn.rollback()
                    print(f"Database error on remove_from_cart: {e}")
                    return {"error": "Failed to remove item from cart due to a database error."}
                finally:
                    cursor.close()
                    conn.close()
            else:
                # This is the improved, more customer-friendly response.
                return {
                    "query": data.query,
                    "intent": "remove_from_cart",
                    "response_text": "I'm sorry, I couldn't figure out which product you meant. Could you please tell me the name of the product you want to remove?"
                }
        
        # ... (rest of the intents: detail, compare, customer_service, search) ...
        elif intent == 'detail':
            # Logic for 'detail' intent: retrieve and return product description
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
                conn = get_db_connection()
                cursor = conn.cursor()
                
                try:
                    # Retrieve the full description from the database
                    cursor.execute("SELECT description FROM products WHERE id = %s", (product_to_find['id'],))
                    description = cursor.fetchone()
                finally:
                    cursor.close()
                    conn.close()
                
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

        elif intent == 'compare':
            # Logic for 'compare' intent: compare specified products
            product_identifiers = parsed_data['parameters'].get('products', [])
            products_to_compare = []

            for identifier in product_identifiers:
                product_to_find = None
                if 'index' in identifier and len(data.last_results) > identifier['index']:
                    product_to_find = data.last_results[identifier['index']]
                elif 'name' in identifier:
                    for p in data.last_results:
                        if identifier['name'].lower() in p['name'].lower():
                            product_to_find = p
                            break
                if product_to_find:
                    products_to_compare.append(product_to_find)

            if len(products_to_compare) >= 2:
                # Generate a comparison text using GPT
                comparison_prompt = f"""
                You are a helpful e-commerce assistant. Based on the following product data, provide a concise and clear comparison. Focus on name, brand, category, and price. Do not make up any information.
                Product 1: {json.dumps(products_to_compare[0])}
                Product 2: {json.dumps(products_to_compare[1])}
                """
                if len(products_to_compare) > 2:
                    comparison_prompt += f"\nProduct 3: {json.dumps(products_to_compare[2])}"
                
                comparison_completion = openai.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You provide helpful product comparisons."},
                        {"role": "user", "content": comparison_prompt}
                    ]
                )
                comparison_text = comparison_completion.choices[0].message.content.strip()

                return {
                    "query": data.query,
                    "intent": "compare",
                    "comparison_text": comparison_text
                }
            
            return {
                "query": data.query,
                "intent": "compare",
                "comparison_text": "I need at least two products to compare. Please specify which ones you'd like to compare from the list above."
            }

        elif intent == 'customer_service':
            question = parsed_data['parameters'].get('question', '').lower()
            
            if "return policy" in question:
                response_text = "Our return policy allows returns within 30 days of purchase for a full refund. The item must be in its original condition. For more details, please visit our website's FAQ section."
            elif "shipping" in question or "delivery" in question:
                response_text = "Standard shipping takes 5-7 business days. We also offer expedited options. You can track your order status on your account page."
            else:
                response_text = "I'm sorry, I can only provide information about products and simple store policies. For further assistance, please contact our customer support."
            
            return {
                "query": data.query,
                "intent": "customer_service",
                "response_text": response_text
            }
        
        else: # Default intent is 'search' or fall-through for unhandled intents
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
            conn_request = get_db_connection()
            cursor_request = conn_request.cursor()
            
            try:
                cursor_request.execute(final_query, tuple(query_params_list))
                rows = cursor_request.fetchall()
            finally:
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

@app.get("/cart")
def get_cart():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT product_id, name, description, category, brand, price, quantity FROM cart")
        rows = cursor.fetchall()
        cart_items = []
        for row in rows:
            cart_items.append({
                "id": row[0],
                "name": row[1],
                "description": row[2],
                "category": row[3],
                "brand": row[4],
                "price": row[5],
                "quantity": row[6]
            })
        return {"cart_items": cart_items}
    finally:
        cursor.close()
        conn.close()

@app.post("/clear_cart")
def clear_cart():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM cart")
        conn.commit()
        return {"message": "Shopping cart cleared."}
    finally:
        cursor.close()
        conn.close()