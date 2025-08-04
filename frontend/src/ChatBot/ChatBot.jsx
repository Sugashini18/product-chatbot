import React, { useState, useEffect, useRef } from 'react';
import './Chatbot.css';

// ProductCard component for displaying a single product item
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

// Main ChatBot component
export default function ChatBot() {
  const [messages, setMessages] = useState([
    { sender: 'bot', text: 'Hi! How can I help you find a product today?' }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const chatBodyRef = useRef(null);

  const handleSend = async () => {
    if (input.trim() === '') return;

    const userMessage = { sender: 'user', text: input };
    setMessages((prevMessages) => [...prevMessages, userMessage]);
    setInput('');
    setIsLoading(true);

    try {
      // Simulate fetching product data from an API
      const response = await fetch("http://localhost:8000/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: input }),
      });

      const data = await response.json();
      console.log("data", data);

      let botMessage;

      if (data.results && data.results.length > 0) {
        // If products are found, we store the full results array
        botMessage = {
          sender: 'bot',
          text: `Here are some products that match your request:`,
          results: data.results,
        };
      } else {
        // If no products, we send a simple text message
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
            {/* Conditional rendering: if the message has results, render the product cards in a grid */}
            {msg.results ? (
              <>
                <div>{msg.text}</div>
                {/* This is the new div for the product grid */}
                <div className="product-grid">
                  {msg.results.map((product, productIdx) => (
                    <ProductCard key={productIdx} product={product} />
                  ))}
                </div>
              </>
            ) : (
              // Otherwise, render the regular text message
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

// /* eslint-disable no-unused-vars */
// import React, { useState } from 'react';
// import './Chatbot.css';

// export default function ChatBot() {
//   const [messages, setMessages] = useState([
//     { sender: 'bot', text: 'Hi! How can I help you find a product today?' }
//   ]);
//   const [input, setInput] = useState('');

//   const handleSend = async () => {
//     if (input.trim() === '') return;

//     const newMessages = [...messages, { sender: 'user', text: input }];
//     setMessages(newMessages);
//     setInput('');

//     try {
//       const response = await fetch("http://localhost:8000/ask", {
//         method: "POST",
//         headers: { "Content-Type": "application/json" },
//         body: JSON.stringify({ query: input }),
//       });

//       const data = await response.json();
//       console.log("data", data);

//       let botText = '';

//       // If GPT returns a clarification response
//       if (
//         data.query.toLowerCase().includes("please provide more details") ||
//         data.query.toLowerCase().includes("clarify") ||
//         data.query.toLowerCase().includes("not provide clear context")
//       ) {
//         botText = data.query;
//       }
//       // If matching brands found
//       else if (data.results && data.results.length > 0) {
//         botText = `Here are some matching brands:\n• ${data.results.join('\n• ')}`;
//       }
//       // If nothing useful
//       else {
//         botText = `Sorry, I couldn’t find an answer for "${input}".`;
//       }
//       console.log("botText", JSON.parse(botText))
//       setMessages([...newMessages, { sender: 'bot', text: botText }]);
//     } catch (error) {
//       console.error('Error fetching response:', error);
//       setMessages([
//         ...newMessages,
//         { sender: 'bot', text: 'Oops! Something went wrong. Please try again later.' },
//       ]);
//     }
//   };

//   const handleKeyPress = (e) => {
//     if (e.key === 'Enter') handleSend();
//   };

//   return (
//     <div className="chat-container">
//       <div className="chat-header">🛍️ Product Chatbot</div>
//       <div className="chat-body">
//         {messages.map((msg, idx) => (
//           <div key={idx} className={`chat-message ${msg.sender}`}>
//             {msg.text.split('\n').map((line, i) => (
//               <div key={i}>{line}</div>
//             ))}
//           </div>
//         ))}
//       </div>
//       <div className="chat-footer">
//         <input
//           type="text"
//           value={input}
//           placeholder="Type your product question..."
//           onChange={(e) => setInput(e.target.value)}
//           onKeyDown={handleKeyPress}
//         />
//         <button onClick={handleSend}>Send</button>
//       </div>
//     </div>
//   );
// }
