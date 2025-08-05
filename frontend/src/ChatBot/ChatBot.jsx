import React, { useState, useEffect, useRef } from 'react';
import './Chatbot.css';

const ProductCard = ({ product }) => {
    return (
        <div className="product-card">
            <div className="product-info">
                <span className="product-name">{product.name}</span>
                <span className="product-category">Category: {product.category}</span>
                <span className="product-brand">Brand: {product.brand}</span>
                <span className="product-price">Price: ${product.price.toFixed(2)}</span>
            </div>
        </div>
    );
};

export default function ChatBot() {
    const [messages, setMessages] = useState([
        { sender: 'bot', text: 'Hi! How can I help you find a product today?' }
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [lastResults, setLastResults] = useState([]); // New state for last search results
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

    const handleSend = async () => {
        if (input.trim() === '') return;

        const userMessage = { sender: 'user', text: input };
        setMessages((prevMessages) => [...prevMessages, userMessage]);
        setInput('');
        setIsLoading(true);

        const normalizedInput = input.trim().toLowerCase();
        const matchedResponse = casualKeywords.find(item => 
            item.keywords.some(keyword => normalizedInput.includes(keyword.toLowerCase()))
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
                        last_results: lastResults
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
                    } else {
                        botMessage = {
                            sender: 'bot',
                            text: `Sorry, I couldn’t find any products for "${input}".`,
                        };
                        setLastResults([]);
                    }
                } else if (data.intent === 'detail') {
                    if (data.product_details) {
                        botMessage = {
                            sender: 'bot',
                            text: `Here are more details about ${data.product_details.name}:\n\n${data.product_details.description}`,
                        };
                    } else {
                        botMessage = {
                            sender: 'bot',
                            text: `I couldn't find the details for that product.`,
                        };
                    }
                } else {
                    botMessage = {
                        sender: 'bot',
                        text: `Sorry, I couldn’t find an answer for "${input}".`,
                    };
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

    return (
        <div className="chat-container">
            <div className="chat-header">🛍️ Product Chatbot</div>
            <div className="chat-body" ref={chatBodyRef}>
                {messages.map((msg, idx) => (
                    <div key={idx} className={`chat-message ${msg.sender}`}>
                        {msg.results ? (
                            <>
                                <div>{msg.text}</div>
                                <div className="product-grid">
                                    {msg.results.map((product, productIdx) => (
                                        <ProductCard key={productIdx} product={product} />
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