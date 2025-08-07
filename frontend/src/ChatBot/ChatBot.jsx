import React, { useState, useEffect, useRef } from 'react';
import './Chatbot.css';

const ProductCard = ({ product, onAddToCart }) => {
    return (
        <div className="product-card">
            <div className="product-info">
                <span className="product-name">{product.name}</span>
                <span className="product-category">Category: {product.category}</span>
                <span className="product-brand">Brand: {product.brand}</span>
                <span className="product-price">Price: ${product.price.toFixed(2)}</span>
            </div>
            <button  className="add-to-cart-button" 
                onClick={() => onAddToCart(product)}>
                Add to Cart
            </button>
        </div>
    );
};

export default function ChatBot() {
    const [messages, setMessages] = useState([
        { sender: 'bot', text: 'Hi! How can I help you find a product today?' }
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [lastResults, setLastResults] = useState([]);
    const [cart, setCart] = useState([]); 
    const [lastReferencedProduct, setLastReferencedProduct] = useState(null); 
    const [isCartOpen, setIsCartOpen] = useState(false);
    const chatBodyRef = useRef(null);

    const casualKeywords = [
    { keywords: ['hi', 'Hi'], response: "Hi there! How can I help you find a product today?" },
    { keywords: ['hello', 'Hello'], response: "Hello! What can I assist you with?" },
    { keywords: ['what is your name'], response: "I am a product chatbot." },
    { keywords: ['good morning', 'Good Morning'], response: "Good morning! How can I help you start your day?" },
    { keywords: ['good afternoon', 'Good Afternoon'], response: "Good afternoon! What are you looking for today?" },
    { keywords: ['good evening', 'Good Evening'], response: "Good evening! What can I help you find tonight?" },
    { keywords: ['how are you', 'How are you', 'how r u'], response: "I'm fine, thanks for asking! How can I help you?" },
    { keywords: ['thank you', 'thanks', 'Thanks', 'Thank you'], response: "You're welcome! Is there anything else I can help you with?" },
    { keywords: ['bye', 'goodbye', 'Good bye', 'Bye', 'Good Bye'], response: "Goodbye! Feel free to come back anytime." },
  ];

    const totalQuantity = cart.reduce((sum, item) => sum + item.quantity, 0);
    const totalAmount = cart.reduce((sum, item) => sum + (item.price * item.quantity), 0);

    const fetchCart = async () => {
        try {
            const response = await fetch("http://localhost:8000/cart");
            const data = await response.json();
            setCart(data.cart_items);
        } catch (error) {
            console.error("Error fetching cart:", error);
        }
    };

    const handleClearCart = async () => {
        try {
            setIsLoading(true);
            await fetch("http://localhost:8000/clear_cart", { method: "POST" });
            setCart([]);
            setMessages((prevMessages) => [
                ...prevMessages,
                { sender: 'bot', text: 'Your shopping cart has been cleared.' }
            ]);
            setLastReferencedProduct(null);
        } catch (error) {
            console.error("Error clearing cart:", error);
            setMessages((prevMessages) => [
                ...prevMessages,
                { sender: 'bot', text: 'Failed to clear cart. Please try again.' }
            ]);
        } finally {
            setIsLoading(false);
        }
    };

    const handleRemoveOneItem = async (productId, productName) => {
        const query = `remove one ${productName} from my cart`;
        
        setMessages((prevMessages) => [...prevMessages, { sender: 'user', text: query }]);
        setInput(''); 
        setIsLoading(true);

        try {
            const response = await fetch("http://localhost:8000/ask", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ 
                    query: query,
                    last_results: lastResults,
                    last_referenced_product: lastReferencedProduct 
                }),
            });
            const data = await response.json();
            let botMessage;

            if (data.intent === 'remove_from_cart') {
                botMessage = {
                    sender: 'bot',
                    text: data.response_text,
                };
                fetchCart();
            } else {
                botMessage = {
                    sender: 'bot',
                    text: `Failed to remove ${productName} from cart. Please try again or type your request.`,
                };
            }
            setMessages((prevMessages) => [...prevMessages, botMessage]);
        } catch (error) {
            console.error('Error removing item:', error);
            setMessages((prevMessages) => [
                ...prevMessages,
                { sender: 'bot', text: 'Oops! Something went wrong while removing the item.' },
            ]);
        } finally {
            setIsLoading(false);
        }
    };

    const handleSend = async () => {
        if (input.trim() === '') return;

        const userMessage = { sender: 'user', text: input };
        setMessages((prevMessages) => [...prevMessages, userMessage]);
        setInput('');
        setIsLoading(true);

        const normalizedInput = input.trim().toLowerCase();
        const matchedResponse = casualKeywords.find(item =>
            item.keywords.some(keyword => {
                const regex = new RegExp(`\\b${keyword.toLowerCase()}\\b`, 'i');
                return regex.test(normalizedInput);
            })
        );

        if (matchedResponse) {
            const botMessage = { sender: 'bot', text: matchedResponse.response };
            setMessages((prevMessages) => [...prevMessages, botMessage]);
            setIsLoading(false);
        } else {
            try {
                const response = await fetch("http://localhost:8000/ask", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        query: input,
                        last_results: lastResults,
                        last_referenced_product: lastReferencedProduct
                    }),
                });

                const data = await response.json();
                let botMessage;

                if (data.intent === 'search') {
                    if (data.results && data.results.length > 0) {
                        botMessage = {
                            sender: 'bot',
                            text: `Here are some products that match your request:`,
                            results: data.results,
                        };
                        setLastResults(data.results);
                        if (data.results.length === 1) {
                            setLastReferencedProduct(data.results[0]);
                        } else {
                            setLastReferencedProduct(null);
                        }
                    } else {
                        botMessage = {
                            sender: 'bot',
                            text: `Sorry, I couldn’t find any products for "${input}".`,
                        };
                        setLastResults([]);
                        setLastReferencedProduct(null);
                    }
                } else if (data.intent === 'detail') {
                    if (data.product_details) {
                        botMessage = {
                            sender: 'bot',
                            text: `Here are more details about ${data.product_details.name}:\n\n${data.product_details.description}`,
                        };
                        setLastReferencedProduct(data.product_details);
                    } else {
                        botMessage = {
                            sender: 'bot',
                            text: `I couldn't find the details for that product.`,
                        };
                        setLastReferencedProduct(null);
                    }
                } else if (data.intent === 'compare') {
                    botMessage = {
                        sender: 'bot',
                        text: data.comparison_text,
                    };
                    setLastReferencedProduct(null);
                } else if (data.intent === 'add_to_cart') {
                    botMessage = {
                        sender: 'bot',
                        text: data.response_text,
                    };
                    fetchCart();
                    if (data.product_added) {
                        setLastReferencedProduct(data.product_added);
                    } else {
                        setLastReferencedProduct(null);
                    }
                } else if (data.intent === 'remove_from_cart') {
                    botMessage = {
                        sender: 'bot',
                        text: data.response_text,
                    };
                    fetchCart();
                    setLastReferencedProduct(null);
                } else if (data.intent === 'customer_service') {
                    botMessage = {
                        sender: 'bot',
                        text: data.response_text,
                    };
                    setLastReferencedProduct(null);
                } else {
                    botMessage = {
                        sender: 'bot',
                        text: data.response_text || `Sorry, I couldn’t find an answer for "${input}".`,
                    };
                    setLastReferencedProduct(null);
                }
                setMessages((prevMessages) => [...prevMessages, botMessage]);
            } catch (error) {
                console.error('Error fetching response:', error);
                setMessages((prevMessages) => [
                    ...prevMessages,
                    {
                        sender: 'bot',
                        text: 'Oops! Something went wrong. Please try again later.',
                    },
                ]);
            } finally {
                setIsLoading(false);
            }
        }
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter' && !isLoading) {
            handleSend();
        }
    };

    useEffect(() => {
        if (chatBodyRef.current) {
            chatBodyRef.current.scrollTop = chatBodyRef.current.scrollHeight;
        }
    }, [messages]);

    useEffect(() => {
        fetchCart();
    }, []);

    const handleAddToCart = async (product) => {
        const query = 'add one of the same product to my cart';
        setMessages((prevMessages) => [...prevMessages, { sender: 'user', text: `Add ${product.name} to my cart.` }]);
        setIsLoading(true);

        try {
            const response = await fetch("http://localhost:8000/ask", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    query: query,
                    last_referenced_product: product,
                    last_results: lastResults
                }),
            });

            const data = await response.json();
            let botMessage;

            if (data.intent === 'add_to_cart' && data.response_text) {
                botMessage = {
                    sender: 'bot',
                    text: data.response_text,
                };
                fetchCart();
            } else {
                botMessage = {
                    sender: 'bot',
                    text: `Failed to add ${product.name} to cart. Please try again.`,
                };
            }
            setMessages((prevMessages) => [...prevMessages, botMessage]);
        } catch (error) {
            console.error('Error adding item:', error);
            setMessages((prevMessages) => [
                ...prevMessages,
                { sender: 'bot', text: 'Oops! Something went wrong while adding the item.' },
            ]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="chat-container">
            <div className="chat-header">🛍️ Product Chatbot</div>

            {/* Floating Cart Icon Button */}
            <button className="floating-cart-button" onClick={() => setIsCartOpen(!isCartOpen)}>
                <img src="/cart.png" alt="Cart" className="cart-icon-image" />
                {totalQuantity > 0 && <span className="cart-item-count">{totalQuantity}</span>}
            </button>

            {/* Cart Pop-up */}
            <div className={`cart-popup ${isCartOpen ? 'open' : ''}`}>
                <div className="cart-popup-header">
                    <h3>🛒 Your Cart</h3>
                    <button className="close-cart-button" onClick={() => setIsCartOpen(false)}>✖</button>
                </div>
                <div className="cart-popup-body">
                    {cart.length === 0 ? (
                        <p>Your cart is empty.</p>
                    ) : (
                        <>
                            <ul>
                                {cart.map((item) => (
                                    <li key={item.id}>
                                        <span className="cart-item-name">{item.name}</span>
                                        <span className="cart-item-quantity">x{item.quantity}</span>
                                        <span className="cart-item-price">${(item.price * item.quantity).toFixed(2)}</span>
                                        <button 
                                            onClick={() => handleRemoveOneItem(item.id, item.name)} 
                                            disabled={isLoading}
                                            className="remove-item-button"
                                        >
                                            Remove 1
                                        </button>
                                    </li>
                                ))}
                            </ul>
                        </>
                    )}
                </div>
                <div className="cart-popup-footer">
                    <div className="cart-summary">
                        <strong>Total: ${totalAmount.toFixed(2)}</strong>
                    </div>
                    {cart.length > 0 && (
                        <button onClick={handleClearCart} disabled={isLoading} className="clear-cart-button">
                            Clear All
                        </button>
                    )}
                </div>
            </div>

            <div className="chat-body" ref={chatBodyRef}>
                {messages.map((msg, idx) => (
                    <div key={idx} className={`chat-message ${msg.sender}`}>
                        {msg.results ? (
                            <>
                                <div>{msg.text}</div>
                                <div className="product-grid">
                                    {msg.results.map((product, productIdx) => (
                                        <ProductCard key={productIdx} product={product} onAddToCart={handleAddToCart} />
                                    ))}
                                </div>
                            </>
                        ) : (
                            msg.text.split('\n').map((line, i) => (
                                <div key={i}>{line}</div>
                            ))
                        )}
                    </div>
                ))}
                {isLoading && (
                    <div className="chat-message bot loading-message">searching ...</div>
                )}
            </div>
            <div className="chat-footer">
                <input
                    type="text"
                    value={input}
                    placeholder="Type your product question..."
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyPress}
                    disabled={isLoading}
                />
                <button onClick={handleSend} disabled={isLoading || input.trim() === ''}>
                    {isLoading ? 'Searching...' : 'Search'}
                </button>
            </div>
        </div>
    );
}