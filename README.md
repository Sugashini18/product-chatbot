# product-chatbot

after clone 
run the command 
1. project main folder -> 
    1. python -m venv venv -> run the python interpreter 
    2. .\venv\Scripts\activate -> activate a Python virtual environment
    3. pip install -r requirements.txt - install necessary import
    3. uvicorn main:app --reload -> starts a web server to run a web application. It's most commonly used with frameworks like FastAPI (Uvicorn is a high-performance ASGI (Asynchronous Server Gateway Interface) web server, perfect for modern asynchronous Python frameworks.)
    4. python insert-products.py -> execute a Python script.
    
2. inside the frontend folder
    1. npm install ->  install package
    2. npm run dev -> open the react local server