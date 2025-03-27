import { useState } from "react";
import axios from "axios";
import BookCard from "./components/BookCard";

function App() {
  const [messages, setMessages] = useState([
    { from: "bot", text: "📚 Salut ! Quel livre as-tu adoré récemment ?" }
  ]);
  const [input, setInput] = useState("");
  const [step, setStep] = useState(1);
  const [bookTitle, setBookTitle] = useState("");
  const [userFeeling, setUserFeeling] = useState("");

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage = { from: "user", text: input };
    const updatedMessages = [...messages, userMessage];
    setMessages(updatedMessages);
    setInput("");

    if (step === 1) {
      setBookTitle(input);
      setMessages([
        ...updatedMessages,
        { from: "bot", text: `✨ Super ! Qu’as-tu aimé dans "${input}" ?` }
      ]);
      setStep(2);
    } else if (step === 2) {
      setUserFeeling(input);
      setMessages([
        ...updatedMessages,
        { from: "bot", text: "🤔 Je réfléchis à une belle recommandation pour toi..." }
      ]);
      setStep(3);

      try {
        const res = await axios.post("http://127.0.0.1:8000/chatbot/", {
          title: bookTitle,
          feeling: input
        });

        const { reply, book } = res.data;

        setMessages(prev => [
          ...prev,
          { from: "bot", text: reply },
          { from: "bot", text: <BookCard book={book} /> }
        ]);
      } catch (error) {
        console.error(error);
        setMessages(prev => [
          ...prev,
          { from: "bot", text: "❌ Une erreur est survenue lors de la recommandation." }
        ]);
      }
    }
  };

  return (
    <div style={{
      maxWidth: 600,
      margin: "0 auto",
      padding: "1rem",
      fontFamily: "Arial, sans-serif"
    }}>
      <h1>📖 BookBot</h1>

      <div style={{
        minHeight: 300,
        marginBottom: 16,
        backgroundColor: "#f5f5f5",
        padding: "10px",
        borderRadius: "10px"
      }}>
        {messages.map((msg, i) => (
          <div key={i} style={{
            background: msg.from === "bot" ? "#e6f0ff" : "#d9f7be",
            padding: "10px",
            margin: "5px 0",
            borderRadius: "8px"
          }}>
            {typeof msg.text === "string" ? msg.text : msg.text}
          </div>
        ))}
      </div>

      <div style={{ display: "flex", gap: "10px" }}>
        <input
          type="text"
          value={input}
          placeholder="Écris ta réponse..."
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === "Enter" && handleSend()}
          style={{
            flexGrow: 1,
            padding: "10px",
            borderRadius: "6px",
            border: "1px solid #ccc"
          }}
        />
        <button
          onClick={handleSend}
          style={{
            padding: "10px 16px",
            borderRadius: "6px",
            border: "none",
            backgroundColor: "#007bff",
            color: "white",
            cursor: "pointer"
          }}
        >
          Envoyer
        </button>
      </div>
    </div>
  );
}

export default App;
