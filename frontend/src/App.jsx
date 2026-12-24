import { useEffect, useRef, useState } from "react";
import LoanCard from "./components/LoanCard";
import Shelf from "./components/Shelf";
import { EXAMPLES } from "./data/examples";
import recorded from "./data/recorded.json";
import { DEFAULT_PROVIDER, explainError, fetchEngines, recommend } from "./lib/api";
import "./App.css";

const REPOSITORY = "https://github.com/yanimohellebi26/recommendation-livre";
const EMPTY_CARD = { title: "", feeling: "", mode: "flash", provider: DEFAULT_PROVIDER };
const DATE_LINES = 4;

const longDate = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

/** What the API does with a card, in order. It reports no progress, so no step is ticked off. */
function Waiting({ title }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="waiting">
      <p className="waiting__clock" aria-hidden="true">{seconds}s</p>
      <div>
        <p role="status">Your card is at the desk. Three things happen before the books arrive:</p>
        <ol>
          <li>Open Library is searched for <cite>{title}</cite> and its subjects.</li>
          <li>The model picks three books from your sentence.</li>
          <li>Each pick is looked up on Open Library for its cover and dates.</li>
        </ol>
        {seconds >= 15 && <p>This one is taking longer than usual. It is still running.</p>}
      </div>
    </div>
  );
}

function App() {
  const [card, setCard] = useState(EMPTY_CARD);
  const [engines, setEngines] = useState({});
  const [stamps, setStamps] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  // { title, recordedAt?, seconds?, id, ...the API's answer }
  const [answer, setAnswer] = useState(null);

  const titleRef = useRef(null);
  const submitRef = useRef(null);
  const headingRef = useRef(null);

  useEffect(() => {
    fetchEngines().then(setEngines).catch(() => {});
  }, []);

  useEffect(() => {
    if (!answer) return;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    headingRef.current?.focus({ preventScroll: true });
    headingRef.current?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }, [answer]);

  const submit = async () => {
    const started = new Date();
    const title = card.title.trim();
    setStamps((previous) => {
      const next = { id: (previous.at(-1)?.id ?? -1) + 1, date: started };
      return previous.length === DATE_LINES ? [next] : [...previous, next];
    });
    setError("");
    setAnswer(null);
    setLoading(true);
    try {
      const data = await recommend({ ...card, title, feeling: card.feeling.trim() });
      setAnswer({ ...data, title, id: started.getTime(), seconds: Math.round((Date.now() - started) / 1000) });
    } catch (failure) {
      setError(explainError(failure));
    } finally {
      setLoading(false);
    }
  };

  const pickExample = (example) => {
    setCard((current) => ({ ...current, ...example }));
    // Focus once React has enabled the button.
    requestAnimationFrame(() => submitRef.current?.focus());
  };

  const showRecorded = () => {
    const match = recorded.find(({ title }) => title === card.title.trim()) || recorded[0];
    setError("");
    setCard((current) => ({ ...current, title: match.title, feeling: match.feeling }));
    setAnswer({ ...match.answer, title: match.title, recordedAt: match.recordedAt, id: Date.now() });
  };

  const changeSentence = () => {
    titleRef.current?.focus();
    titleRef.current?.select();
  };

  const model = answer?.model || Object.values(engines)[0];

  return (
    <div className="room">
      <header className="top">
        <p className="wordmark">BookBot</p>
        <a href={REPOSITORY}>Source code</a>
      </header>

      <main>
        <h1>Finish the sentence, get three books</h1>

        <LoanCard
          card={card}
          onChange={setCard}
          onSubmit={submit}
          engines={engines}
          stamps={stamps}
          dateLines={DATE_LINES}
          loading={loading}
          titleRef={titleRef}
          submitRef={submitRef}
        />

        <div className="desk">
          {loading && <Waiting title={card.title.trim()} />}

          {error && (
            <div className="trouble" role="alert">
              <p>{error}</p>
              <p>
                Meanwhile, you can look at a real answer saved on {longDate(recorded[0].recordedAt)}.{" "}
                <button type="button" onClick={showRecorded}>Show the saved answer</button>
              </p>
            </div>
          )}

          {!loading && !error && (
            <div className="examples">
              <p id="examples-title">No book in mind? Borrow a sentence:</p>
              <ul aria-labelledby="examples-title">
                {EXAMPLES.map((example) => (
                  <li key={example.title}>
                    <button type="button" onClick={() => pickExample(example)}>
                      <b>{example.title}</b> because {example.feeling}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <section className="results" aria-label="Recommended books">
          {answer && (
            <div className="results__intro">
              <h2 ref={headingRef} tabIndex={-1}>After {answer.title}</h2>
              <div>
                {answer.recordedAt && (
                  <p className="results__recorded">
                    Saved answer from {longDate(answer.recordedAt)}, shown as the model wrote it, with the publication years checked since.
                  </p>
                )}
                <p>{answer.reply}</p>
                <p className="results__model">
                  Chosen by {answer.model}{answer.seconds ? ` in ${answer.seconds} seconds` : ""}.{" "}
                  <button type="button" onClick={changeSentence}>Change the sentence</button>
                </p>
              </div>
            </div>
          )}
          <Shelf key={answer?.id ?? "empty"} answer={answer} loading={loading} />
        </section>
      </main>

      <footer className="bottom">
        <p>
          A language model{model ? ` (${model})` : ""} picks the books and writes the reasons. Covers, authors
          and dates come from <a href="https://openlibrary.org">Open Library</a> when it knows the book.
        </p>
        <p>
          Asked about 50 books with two opposite feelings each, the model repeated 7% of its picks.{" "}
          <a href={`${REPOSITORY}#does-the-feeling-really-matter`}>How that was measured</a>
        </p>
      </footer>
    </div>
  );
}

export default App;
