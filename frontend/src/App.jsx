import { useEffect, useRef, useState } from "react";
import LoanCard from "./components/LoanCard";
import Shelf from "./components/Shelf";
import recorded from "./data/recorded.json";
import { DEFAULT_PROVIDER, explainError, fetchEngines, recommend } from "./lib/api";
import { OWN, editCard } from "./lib/card";
import "./App.css";

const REPOSITORY = "https://github.com/yanimohellebi26/recommendation-livre";
const DATE_LINES = 4;

const noon = (iso) => new Date(`${iso}T12:00:00`);
const longDate = (iso) =>
  noon(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

const savedAnswer = ({ title, recordedAt, answer }) => ({ ...answer, title, recordedAt });
const savedStamps = (index) => [{ id: index, date: noon(recorded[index].recordedAt) }];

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
  // The page opens on a saved card and its answer, so there is a result to read before typing.
  const [view, setView] = useState(0);
  const [card, setCard] = useState({
    title: recorded[0].title,
    feeling: recorded[0].feeling,
    mode: "flash",
    provider: DEFAULT_PROVIDER,
  });
  const [stamps, setStamps] = useState(() => savedStamps(0));
  // { title, recordedAt? or id and seconds, ...the API's answer }
  const [answer, setAnswer] = useState(() => savedAnswer(recorded[0]));
  const [engines, setEngines] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const own = useRef(null); // the visitor's card, kept while they look at a saved one
  const titleRef = useRef(null);
  const headingRef = useRef(null);
  const liveId = answer?.id;

  useEffect(() => {
    fetchEngines().then(setEngines).catch(() => {});
  }, []);

  // A live answer takes the focus. Saved ones change in place, next to the tab just pressed.
  useEffect(() => {
    if (!liveId) return;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const stacked = window.matchMedia("(max-width: 1150px)").matches;
    headingRef.current?.focus({ preventScroll: true });
    headingRef.current?.scrollIntoView({
      behavior: calm ? "auto" : "smooth",
      block: stacked ? "start" : "nearest",
    });
  }, [liveId]);

  const edit = (next) => {
    const edited = editCard(view, card, next);
    if (edited.view !== view) setStamps([]);
    setView(edited.view);
    setCard(edited.card);
  };

  const submit = async () => {
    const started = new Date();
    const title = card.title.trim();
    const earlier = view === OWN && stamps.length < DATE_LINES ? stamps : [];
    setView(OWN);
    setStamps([...earlier, { id: (stamps.at(-1)?.id ?? recorded.length) + 1, date: started }]);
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

  const openSaved = (index) => {
    if (view === OWN) own.current = { card, stamps, answer };
    const { title, feeling } = recorded[index];
    setView(index);
    setCard((current) => ({ ...current, title, feeling }));
    setStamps(savedStamps(index));
    setAnswer(savedAnswer(recorded[index]));
    setError("");
  };

  /** The visitor's card: the one they left, or a blank one. */
  const openOwn = (kept) => {
    setView(OWN);
    setCard((current) => ({ ...current, title: kept?.card.title ?? "", feeling: kept?.card.feeling ?? "" }));
    setStamps(kept?.stamps ?? []);
    setAnswer(kept?.answer ?? null);
    setError("");
    titleRef.current?.focus();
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

        <div className="counter">
          <div>
            <div className="tabs" role="group" aria-label="Cards">
              {recorded.map(({ title }, index) => (
                <button
                  type="button"
                  key={title}
                  aria-pressed={view === index}
                  disabled={loading}
                  onClick={() => openSaved(index)}
                >
                  {title}
                </button>
              ))}
              <button
                type="button"
                aria-pressed={view === OWN}
                disabled={loading}
                onClick={() => view !== OWN && openOwn(own.current)}
              >
                Your own book
              </button>
            </div>

            <LoanCard
              card={card}
              onChange={edit}
              onSubmit={submit}
              engines={engines}
              stamps={stamps}
              dateLines={DATE_LINES}
              loading={loading}
              titleRef={titleRef}
            />
          </div>

          <section className="desk" aria-label="Answer">
            {loading && <Waiting title={card.title.trim()} />}

            {error && (
              <div className="trouble" role="alert">
                <p>{error}</p>
                <p>The three saved answers still open.</p>
                <button type="button" onClick={() => openSaved(0)}>Show a saved answer</button>
              </div>
            )}

            {answer && (
              <>
                <h2 ref={headingRef} tabIndex={-1}>After {answer.title}</h2>
                <p>{answer.reply}</p>
                <p className="desk__model">
                  {answer.recordedAt
                    ? `Saved answer, written by ${answer.model} on ${longDate(answer.recordedAt)}. Publication years were checked since.`
                    : `Chosen by ${answer.model} in ${answer.seconds} seconds.`}
                </p>
                {answer.recordedAt ? (
                  <button type="button" onClick={() => openOwn(null)}>Write your own card</button>
                ) : (
                  <button type="button" onClick={changeSentence}>Change the sentence</button>
                )}
              </>
            )}

            {!loading && !error && !answer && (
              <>
                <h2>A blank card</h2>
                <p>
                  Name a book, then say what stayed with you: a mood, a character, the way it ended. The model
                  reads both.
                </p>
                <p className="desk__model">
                  The coloured books on the shelf come from the three saved cards. Yours will take their place.
                </p>
              </>
            )}
          </section>
        </div>

        <section aria-label="Recommended books">
          <Shelf
            key={liveId ?? (loading ? "searching" : "saved")}
            answer={answer}
            saved={recorded}
            facing={answer?.recordedAt ? recorded.findIndex(({ title }) => title === answer.title) : -1}
            onPickSaved={openSaved}
            loading={loading}
          />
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
