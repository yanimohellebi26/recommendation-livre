import { useEffect, useMemo, useRef, useState } from "react";
import axios from "axios";
import BookCard from "./components/BookCard";
import "./App.css";
import {
  ArrowLeft,
  Bot,
  BookOpen,
  Layers3,
  RefreshCw,
  RotateCcw,
  SendHorizontal,
  Settings,
  Sparkles,
  User,
  Zap,
} from "lucide-react";

const FEELING_MAX_LENGTH = 500;

const API_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV
    ? "http://127.0.0.1:8000"
    : "https://recommendation-livre.onrender.com");

// The API runs on a free tier that sleeps when idle; a cold start can take about a minute.
const SLOW_HINT_DELAY_MS = 12000;

const LOADING_MESSAGES = [
  "Searching the shelves...",
  "Reading between the lines...",
  "Finding your perfect match...",
  "Almost there...",
];

function getErrorMessage(error) {
  if (!error.response) {
    return "Can't reach the server right now. Check your connection and try again.";
  }
  const status = error.response.status;
  if (status === 429) {
    // The API says whether it is the per-minute limit or the demo's daily one.
    return error.response.data?.detail || "Too many requests. Please wait a minute, then try again.";
  }
  if (status === 503) {
    return "The recommendation service is temporarily unavailable. Please try again in a moment.";
  }
  if (status === 502) {
    return "I received an unexpected response. Please try again — results may vary.";
  }
  if (status === 422) {
    return error.response.data?.detail || "The input didn't look right. Please adjust and try again.";
  }
  if (status === 400) {
    return error.response.data?.detail || "Something was off with the request. Please try again.";
  }
  return "Something went wrong on my end. Give it another try in a moment.";
}

const WELCOME_MESSAGE = {
  from: "bot",
  text: "Welcome! Tell me about a book that stayed with you \u2014 I'll find your next favorite.",
};

function App() {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [books, setBooks] = useState(null);
  const [insights, setInsights] = useState({});
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState(LOADING_MESSAGES[0]);
  const [showSlowHint, setShowSlowHint] = useState(false);
  const [step, setStep] = useState(1);
  const [bookTitle, setBookTitle] = useState("");
  const [feeling, setFeeling] = useState("");
  const [titleInput, setTitleInput] = useState("");
  const [mode, setMode] = useState("flash");
  const [provider, setProvider] = useState(import.meta.env.VITE_DEFAULT_PROVIDER || "auto");
  // Engines the API can really use ({ provider: model name }), as reported by /health.
  const [engines, setEngines] = useState({});
  const [answeredBy, setAnsweredBy] = useState("");
  const [showSettings, setShowSettings] = useState(false);

  const conversationEndRef = useRef(null);
  const resultsRef = useRef(null);

  const suggestions = useMemo(
    () => [
      { key: "popular", label: "Popular Pick", tone: "warm" },
      { key: "deep", label: "Deep Dive", tone: "deep" },
      { key: "character", label: "Character Match", tone: "character" },
    ],
    []
  );

  // Wake the API up while the visitor is still typing, so the first recommendation is faster.
  useEffect(() => {
    axios
      .get(`${API_URL}/health`, { timeout: 90000 })
      .then((response) => setEngines(response.data.models || {}))
      .catch(() => {});
  }, []);

  useEffect(() => {
    conversationEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    if (books) {
      const timer = setTimeout(() => {
        resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 200);
      return () => clearTimeout(timer);
    }
  }, [books]);

  // Rotate loading messages every 4 seconds
  useEffect(() => {
    if (!loading) {
      setLoadingMessage(LOADING_MESSAGES[0]);
      setShowSlowHint(false);
      return;
    }
    let index = 0;
    const interval = setInterval(() => {
      index = Math.min(index + 1, LOADING_MESSAGES.length - 1);
      setLoadingMessage(LOADING_MESSAGES[index]);
    }, 4000);
    const slowTimer = setTimeout(() => setShowSlowHint(true), SLOW_HINT_DELAY_MS);
    return () => {
      clearInterval(interval);
      clearTimeout(slowTimer);
    };
  }, [loading]);

  const appendMessage = (from, text) => {
    setMessages((prev) => [...prev, { from, text }]);
  };

  const resetConversation = () => {
    setMessages([WELCOME_MESSAGE]);
    setBooks(null);
    setInsights({});
    setStep(1);
    setBookTitle("");
    setFeeling("");
    setTitleInput("");
    setLoading(false);
    setShowSettings(false);
  };

  const goBackToStep1 = () => {
    // Remove the last 2 messages (user title + bot acknowledgment)
    setMessages((prev) => (prev.length >= 3 ? prev.slice(0, -2) : [WELCOME_MESSAGE]));
    setStep(1);
    setBookTitle("");
    setFeeling("");
    setTitleInput("");
  };

  const tryDifferentBooks = () => {
    // Remove the user's feeling message and bot's reply (last 2 messages)
    setMessages((prev) => {
      const trimmed = prev.length >= 3 ? prev.slice(0, -2) : prev;
      return [
        ...trimmed,
        { from: "bot", text: `Let's try a different angle. What else about "${bookTitle}" resonated with you?` },
      ];
    });
    setBooks(null);
    setInsights({});
    setFeeling("");
    setStep(2);
  };

  const askRecommendations = async () => {
    if (!bookTitle || !feeling.trim()) {
      appendMessage("bot", "I need both a title and how it made you feel to find the right books for you.");
      return;
    }

    setLoading(true);

    try {
      const response = await axios.post(`${API_URL}/chatbot/`, {
        title: bookTitle,
        feeling: feeling.trim(),
        mode,
        provider,
      });

      setBooks(response.data.books || null);
      setInsights(response.data.insights || {});
      setAnsweredBy(response.data.model || "");
      setStep(3);
      appendMessage("bot", response.data.reply || "Here are some books I think you'll love.");
    } catch (error) {
      appendMessage("bot", getErrorMessage(error));
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  const handleTitleSubmit = () => {
    const clean = titleInput.trim();
    if (!clean) return;

    setBookTitle(clean);
    appendMessage("user", clean);
    appendMessage("bot", `"${clean}" \u2014 great taste! What is it about that book that stuck with you?`);
    setTitleInput("");
    setStep(2);
  };

  const handleFeelingSubmit = async () => {
    if (!feeling.trim()) return;
    appendMessage("user", feeling.trim());
    await askRecommendations();
  };

  const currentInput = step === 1 ? titleInput : feeling;
  const currentOnChange = step === 1
    ? (e) => setTitleInput(e.target.value)
    : (e) => setFeeling(e.target.value.slice(0, FEELING_MAX_LENGTH));
  const currentOnSubmit = step === 1 ? handleTitleSubmit : handleFeelingSubmit;
  const currentPlaceholder = step === 1
    ? "Name a book that stayed with you..."
    : "e.g. The loneliness of the protagonist, the bittersweet ending...";

  const stepLabels = ["Choose a book", "Describe your feeling"];

  return (
    <div className="app-shell">
      <div className="ambient-glow" aria-hidden="true" />

      <header className="app-header">
        <div className="brand">
          <div className="brand__icon">
            <BookOpen size={28} strokeWidth={1.5} />
          </div>
          <h1>BookBot</h1>
          <p className="brand__tagline">
            Your personal librarian. Tell me what moved you, and I'll find what's next.
          </p>
        </div>
      </header>

      <main className="reading-nook">
        <div className="conversation" role="log" aria-live="polite">
          {messages.map((msg, index) => (
            <div
              key={`${msg.from}-${index}`}
              className={`bubble bubble--${msg.from}`}
            >
              <div className="bubble__avatar">
                {msg.from === "bot" ? <Bot size={15} /> : <User size={15} />}
              </div>
              <div className="bubble__content">
                <span className="bubble__name">
                  {msg.from === "bot" ? "BookBot" : "You"}
                </span>
                <p className="bubble__text">{msg.text}</p>
              </div>
            </div>
          ))}

          {loading && (
            <div className="bubble bubble--bot bubble--typing" aria-live="assertive">
              <div className="bubble__avatar">
                <Bot size={15} />
              </div>
              <div className="bubble__content">
                <span className="bubble__name">BookBot</span>
                <p className="loading-message">{loadingMessage}</p>
                {showSlowHint && (
                  <p className="loading-hint">
                    The server may be waking up from sleep — the first request can take up to a minute.
                  </p>
                )}
                <div className="typing-dots" aria-label="BookBot is thinking">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            </div>
          )}

          <div ref={conversationEndRef} />
        </div>

        <div className="input-area">
          {step < 3 && (
            <div className="step-indicator">
              Step {step} of 2 &mdash; {stepLabels[step - 1]}
            </div>
          )}

          <div className="settings-row">
            {step === 2 && !loading && (
              <button
                className="pill pill--back"
                onClick={goBackToStep1}
                type="button"
              >
                <ArrowLeft size={13} /> Change book
              </button>
            )}

            <button
              className={`pill ${mode === "flash" ? "pill--active" : ""}`}
              onClick={() => setMode("flash")}
              type="button"
            >
              <Zap size={13} /> Quick
            </button>
            <button
              className={`pill ${mode === "deep" ? "pill--active" : ""}`}
              onClick={() => setMode("deep")}
              type="button"
            >
              <Layers3 size={13} /> Deep
            </button>

            <div className="settings-row__spacer" />

            <button
              className="pill pill--subtle"
              onClick={() => setShowSettings((prev) => !prev)}
              type="button"
              aria-label="Toggle engine settings"
            >
              <Settings size={13} />
            </button>

            {step === 3 && (
              <>
                <button
                  className="pill pill--retry"
                  onClick={tryDifferentBooks}
                  type="button"
                >
                  <RefreshCw size={13} /> Try Different
                </button>
                <button
                  className="pill pill--reset"
                  onClick={resetConversation}
                  type="button"
                >
                  <RotateCcw size={13} /> New Search
                </button>
              </>
            )}
          </div>

          {showSettings && (
            <div className="settings-dropdown">
              <label htmlFor="provider-select">Engine</label>
              <select
                id="provider-select"
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
              >
                <option value="auto">
                  Auto{Object.keys(engines).length > 0 && ` (${Object.values(engines)[0]})`}
                </option>
                {Object.entries(engines).map(([name, model]) => (
                  <option key={name} value={name}>{model}</option>
                ))}
              </select>
            </div>
          )}

          {step < 3 && (
            <>
              <div className="input-row">
                <input
                  type="text"
                  value={currentInput}
                  onChange={currentOnChange}
                  onKeyDown={(e) => e.key === "Enter" && !loading && currentOnSubmit()}
                  placeholder={currentPlaceholder}
                  disabled={loading}
                  maxLength={step === 2 ? FEELING_MAX_LENGTH : undefined}
                />
                <button
                  className="btn-send"
                  type="button"
                  onClick={currentOnSubmit}
                  disabled={loading || !currentInput.trim()}
                  aria-label={step === 1 ? "Submit book title" : "Find my books"}
                >
                  {loading ? (
                    <div className="typing-dots typing-dots--btn">
                      <span />
                      <span />
                      <span />
                    </div>
                  ) : (
                    <SendHorizontal size={18} />
                  )}
                </button>
              </div>
              {step === 2 && (
                <div className={`char-count ${feeling.length > 450 ? (feeling.length >= FEELING_MAX_LENGTH ? "char-count--error" : "char-count--warning") : ""}`}>
                  {feeling.length}/{FEELING_MAX_LENGTH}
                </div>
              )}
            </>
          )}

          {step === 3 && !loading && (
            <p className="step-prompt">
              Your recommendations are below. Try a <strong>different angle</strong> or start a <strong>new search</strong>.
            </p>
          )}
        </div>

        {books && (
          <section className="results-section" ref={resultsRef}>
            <div className="results-intro">
              <Sparkles size={18} />
              <div>
                <h2>Picked for you</h2>
                <p>
                  Books chosen from different angles — a crowd favorite, a deeper literary
                  pick, and one with a character you'll recognize.
                  {answeredBy && ` Recommended by ${answeredBy}.`}
                </p>
              </div>
            </div>

            <div className="book-shelf">
              {suggestions.map((suggestion, i) => (
                <BookCard
                  key={suggestion.key}
                  book={books[suggestion.key]}
                  label={suggestion.label}
                  tone={suggestion.tone}
                  insight={insights?.[suggestion.key]}
                  index={i}
                />
              ))}
            </div>
          </section>
        )}
      </main>

      <footer className="app-footer">
        <p>BookBot finds books through conversation, not algorithms.</p>
      </footer>
    </div>
  );
}

export default App;
