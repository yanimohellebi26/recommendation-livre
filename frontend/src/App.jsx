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
  const [books, setBooks] = useState(null);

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
        { from: "bot", text: `✨ Super ! Qu’as-tu aimé dans « ${input} » ?` }
      ]);
      setStep(2);
    } else if (step === 2) {
      setMessages([
        ...updatedMessages,
        { from: "bot", text: "🤔 Je réfléchis à une belle recommandation pour toi..." }
      ]);
      setStep(3);

      try {
        const res = await axios.post(
          "https://recommendation-livre.onrender.com/chatbot/",
          {
            title: bookTitle,
            feeling: input
          }
        );

        const { reply, books } = res.data;

        setMessages(prev => [
          ...prev,
          {
            from: "bot",
            text: reply.split('\n').map((line, i) => <p key={i} style={{ margin: 0 }}>{line}</p>)
          }
        ]);
        setBooks(books);
      } catch (error) {
        console.error(error);
        setMessages(prev => [
          ...prev,
          {
            from: "bot",
            text: "❌ Une erreur est survenue lors de la recommandation."
          }
        ]);
      }
    }
  };

  return (
    <div style={styles.container}>
      <h1 style={styles.title}>📖 BookBot</h1>

      <div style={styles.chatBox}>
        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              ...styles.message,
              backgroundColor: msg.from === "bot" ? "#eef6ff" : "#d4f7d4",
              alignSelf: msg.from === "bot" ? "flex-start" : "flex-end"
            }}
          >
            {msg.text}
          </div>
        ))}

        {books && (
          <div style={styles.suggestionsContainer}>
            {[
              { label: "🔥 Suggestion populaire", data: books.popular },
              { label: "🧠 Suggestion profonde", data: books.deep },
              { label: "💫 Suggestion par personnage", data: books.character }
            ].map((suggestion, idx) => (
              <div key={idx} style={styles.suggestionBlock}>
                <h3 style={styles.suggestionTitle}>{suggestion.label}</h3>
                {suggestion.data ? (
                  <BookCard book={suggestion.data} />
                ) : (
                  <p style={styles.noSuggestionText}>Aucune suggestion disponible.</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={styles.inputGroup}>
        <input
          type="text"
          value={input}
          placeholder="Écris ta réponse..."
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === "Enter" && handleSend()}
          style={styles.input}
        />
        <button onClick={handleSend} style={styles.button}>
          Envoyer
        </button>
      </div>
    </div>
  );
}

const styles = {
  container: {
    maxWidth: 700,
    margin: "40px auto",
    padding: "20px",
    fontFamily: "Roboto, Arial, sans-serif",
    backgroundColor: "#ffffff",
    boxShadow: "0 4px 10px rgba(0,0,0,0.1)",
    borderRadius: "12px"
  },
  title: {
    textAlign: "center",
    marginBottom: "20px"
  },
  chatBox: {
    minHeight: "300px",
    display: "flex",
    flexDirection: "column",
    padding: "15px",
    backgroundColor: "#f9fafb",
    borderRadius: "10px",
    overflowY: "auto"
  },
  message: {
    padding: "10px 15px",
    margin: "5px 0",
    borderRadius: "12px",
    maxWidth: "80%",
    lineHeight: "1.5"
  },
  inputGroup: {
    display: "flex",
    marginTop: "15px"
  },
  input: {
    flex: 1,
    padding: "12px",
    borderRadius: "6px",
    border: "1px solid #ddd",
    fontSize: "16px"
  },
  button: {
    padding: "12px 18px",
    marginLeft: "10px",
    borderRadius: "6px",
    border: "none",
    backgroundColor: "#1d4ed8",
    color: "#ffffff",
    cursor: "pointer",
    fontSize: "16px"
  },
  suggestionsContainer: {
    marginTop: "20px",
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", // Grille responsive
    gap: "20px",
  },
  suggestionBlock: {
    backgroundColor: "#ffffff",
    borderRadius: "12px",
    padding: "15px",
    boxShadow: "0 4px 12px rgba(0, 0, 0, 0.1)",
    transition: "transform 0.2s",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    textAlign: "center",
  },
  suggestionTitle: {
    marginBottom: "10px",
    fontSize: "1.2rem",
    color: "#1d4ed8",
  },
  noSuggestionText: {
    color: "#888",
    fontStyle: "italic",
  },
};

export default App;