import { useEffect, useRef, useState } from "react";
import { callNumber, cleanDescription, openLibraryUrl, spineSize } from "../lib/books";
import { PLAIN_BINDING, readCover } from "../lib/coverColors";

const BAYS = [
  { key: "popular", label: "Popular", help: "A book many readers know" },
  { key: "deep", label: "Literary", help: "A more demanding read" },
  { key: "character", label: "Similar lead", help: "A main character like the one you loved" },
];

// The library's own bound volumes, on each side of the gap: [width, height %, tone, bands].
const VOLUMES = [
  [
    [[34, 88, 1, 2], [28, 80, 2, 1], [40, 92, 1, 2], [30, 84, 3, 0], [36, 90, 2, 2]],
    [[38, 90, 2, 1], [30, 82, 1, 2], [30, 82, 1, 2], [42, 94, 3, 1], [28, 78, 2, 0]],
  ],
  [
    [[30, 82, 3, 1], [30, 82, 3, 1], [42, 94, 2, 2], [28, 78, 1, 0], [34, 88, 1, 1]],
    [[32, 86, 1, 2], [44, 95, 2, 0], [28, 79, 3, 1], [36, 90, 1, 2], [34, 84, 2, 1]],
  ],
  [
    [[40, 93, 1, 1], [28, 80, 2, 2], [36, 88, 3, 0], [36, 88, 3, 0], [30, 83, 1, 2]],
    [[30, 81, 3, 2], [38, 91, 1, 1], [32, 85, 2, 2], [32, 85, 2, 2], [40, 93, 1, 0]],
  ],
];

function Volumes({ side, volumes }) {
  return (
    <div className={`volumes volumes--${side}`} aria-hidden="true">
      {volumes.map(([width, height, tone, bands], index) => (
        <i
          key={index}
          className={`volume volume--${tone} volume--bands-${bands}`}
          style={{ width, height: `${height}%` }}
        />
      ))}
    </div>
  );
}

function Book({ book, open, onToggle, order }) {
  const [cover, setCover] = useState({ state: "loading", colors: PLAIN_BINDING });
  const { width, height } = spineSize(book.title);

  useEffect(() => {
    if (!book.cover_url) return;
    let current = true;
    readCover(book.cover_url)
      .then((colors) => current && setCover({ state: "ready", colors }))
      .catch(() => current && setCover({ state: "failed", colors: PLAIN_BINDING }));
    return () => { current = false; };
  }, [book.cover_url]);

  const { cloth, band, ink } = cover.colors;
  const style = {
    "--spine": `${width}px`,
    "--height": `${height}%`,
    "--cloth": cloth,
    "--band": band,
    "--ink": ink,
    "--order": order,
  };

  return (
    <button
      type="button"
      className={`book ${open ? "book--open" : ""}`}
      style={style}
      onClick={onToggle}
      aria-expanded={open}
      aria-label={open ? `Put ${book.title} back spine out` : `Turn ${book.title} to its cover`}
    >
      <span className="book__hinge">
        <span className="book__spine">
          <span className="book__title">{book.title}</span>
          <span className="book__label">
            {callNumber(book.title, book.author).split(" ").map((part) => <span key={part}>{part}</span>)}
          </span>
        </span>
        <span className="book__cover">
          {book.cover_url && cover.state !== "failed" ? (
            <img src={book.cover_url} alt="" crossOrigin="anonymous" />
          ) : (
            <span className="book__plain">
              <b>{book.title}</b>
              <span>{book.author}</span>
            </span>
          )}
        </span>
      </span>
    </button>
  );
}

function Slip({ bay, book, insight, open, onToggle, order }) {
  if (!book) {
    return (
      <article className="slip" style={{ "--order": order }}>
        <p className="slip__angle"><b className="slip__label">{bay.label}. </b>{bay.help}</p>
        <p>This place stays empty: the model gave no usable book for it, even when asked twice.</p>
      </article>
    );
  }

  const byline = [book.author, book.year].filter((part) => part && !/^unknown/i.test(part)).join(", ");

  return (
    <article className={`slip ${open ? "slip--open" : ""}`} style={{ "--order": order }}>
      <p className="slip__angle"><b className="slip__label">{bay.label}. </b>{bay.help}</p>
      <h3>{book.title}</h3>
      {byline && <p className="slip__byline">{byline}</p>}
      {book.verified === false && (
        <p className="slip__unverified">Not verified on Open Library. The details come from the model.</p>
      )}
      {insight?.why_match && <p className="slip__why">{insight.why_match}</p>}

      <button type="button" className="slip__toggle" onClick={onToggle} aria-expanded={open}>
        {open ? "Put it back" : "Take it off the shelf"}
        <span className="visually-hidden">: {book.title}</span>
      </button>
    </article>
  );
}

/** The rest of what is known about the open book: full width under the slips, or under its own slip on a phone. */
function Details({ book, insight, order }) {
  const ref = useRef(null);
  const description = cleanDescription(book.description);

  useEffect(() => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // Bring the details into view, but never so far that the cover just turned leaves the screen.
    const hidden = ref.current.getBoundingClientRect().bottom + 16 - window.innerHeight;
    const room = document.querySelector(".shelf").getBoundingClientRect().top - 8;
    const distance = Math.min(hidden, room);
    if (distance > 0) window.scrollBy({ top: distance, behavior: calm ? "auto" : "smooth" });
  }, []);

  return (
    <section className="details" ref={ref} style={{ "--order": order }} aria-label={`More about ${book.title}`}>
      <div>
        {insight?.hook && <p className="details__hook">{insight.hook}</p>}
        {insight?.reading_mood && <p><b>When to read it.</b> {insight.reading_mood}</p>}
      </div>
      <div>
        {description && (
          <p>
            <b>{book.verified === false ? "The model's summary." : "From Open Library."}</b> {description}
          </p>
        )}
        <a href={openLibraryUrl(book)} target="_blank" rel="noreferrer">Search Open Library for this book</a>
      </div>
    </section>
  );
}

/** Three gaps between bound volumes; the recommendations fill them, spine out. */
function Shelf({ answer, loading }) {
  const [openKey, setOpenKey] = useState(null);
  const toggle = (key) => setOpenKey((current) => (current === key ? null : key));

  return (
    <>
      <div className={`shelf ${loading ? "shelf--searching" : ""}`}>
        {BAYS.map(({ key, label }, index) => {
          const book = answer?.books[key];
          return (
            <div className="bay" key={key}>
              <div className="bay__books">
                <Volumes side="left" volumes={VOLUMES[index][0]} />
                {book ? (
                  <Book book={book} order={index} open={openKey === key} onToggle={() => toggle(key)} />
                ) : (
                  <span className="gap" />
                )}
                <Volumes side="right" volumes={VOLUMES[index][1]} />
              </div>
              <div className="bay__edge"><span className="holder">{label}</span></div>
            </div>
          );
        })}
      </div>

      {answer && (
        <div className="slips">
          {BAYS.map((bay, index) => (
            <Slip
              key={bay.key}
              bay={bay}
              book={answer.books[bay.key]}
              insight={answer.insights?.[bay.key]}
              open={openKey === bay.key}
              onToggle={() => toggle(bay.key)}
              order={index}
            />
          ))}
          {openKey && (
            <Details
              key={openKey}
              book={answer.books[openKey]}
              insight={answer.insights?.[openKey]}
              order={BAYS.findIndex(({ key }) => key === openKey)}
            />
          )}
        </div>
      )}
    </>
  );
}

export default Shelf;
