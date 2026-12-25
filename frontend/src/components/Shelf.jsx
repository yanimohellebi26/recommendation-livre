import { useEffect, useRef, useState } from "react";
import bindings from "../data/bindings.json";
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

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** A new book lands spine out, then turns to its cover. A saved one is already there: `facing` alone turns it. */
function Book({ book, isNew = false, facing = false, open = false, onPress, label, order }) {
  const known = bindings[book.cover_url];
  const [colors, setColors] = useState(known || PLAIN_BINDING);
  const [failed, setFailed] = useState(false);
  const [landed, setLanded] = useState(!isNew);
  const { width, height } = spineSize(book.title);

  useEffect(() => {
    if (!isNew) return;
    let current = true;
    const colored = book.cover_url && !known
      ? readCover(book.cover_url).then(
          (read) => current && setColors(read),
          () => current && setFailed(true)
        )
      : null;
    // Wait for the cover, but not for long: the title is printed underneath it.
    Promise.all([sleep(1000 + order * 380), Promise.race([colored, sleep(4000)])])
      .then(() => current && setLanded(true));
    return () => { current = false; };
  }, [book.cover_url, isNew, known, order]);

  const style = {
    "--spine-width": `${width}px`,
    "--height": `${height}%`,
    "--cloth": colors.cloth,
    "--band": colors.band,
    "--ink": colors.ink,
    "--order": order,
  };
  const classes = ["book", isNew && "book--new", facing && landed && "book--facing", open && "book--open"];

  return (
    <button
      type="button"
      className={classes.filter(Boolean).join(" ")}
      style={style}
      onClick={onPress}
      aria-expanded={facing ? open : undefined}
      aria-label={label}
    >
      <span className="book__hinge">
        <span className="book__spine">
          <span className="book__title">{book.title}</span>
          <span className="book__label">
            {callNumber(book.title, book.author).split(" ").map((part) => <span key={part}>{part}</span>)}
          </span>
        </span>
        <span className="book__cover">
          <span className="book__plain">
            <b>{book.title}</b>
            <span>{book.author}</span>
          </span>
          {book.cover_url && !failed && (
            <img src={book.cover_url} alt="" crossOrigin="anonymous" onError={() => setFailed(true)} />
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
        {open ? "Show less" : "More about this book"}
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

/**
 * Without a live answer the shelf holds the books of every saved card: those of the card in view face
 * out, the others stand spine out. A live answer has the shelf to itself.
 */
function Shelf({ answer, saved, facing, onPickSaved, loading }) {
  const [open, setOpen] = useState(null); // { key, title }: the title closes it when the card changes
  const live = Boolean(answer && !answer.recordedAt);
  const openKey = open && open.title === answer?.title && answer.books[open.key] ? open.key : null;
  const toggle = (key) => setOpen(openKey === key ? null : { key, title: answer.title });

  const pick = (key, order, id) => {
    const book = answer.books[key];
    return (
      <Book
        key={id}
        book={book}
        isNew={live}
        facing
        open={openKey === key}
        onPress={() => toggle(key)}
        label={`${openKey === key ? "Show less" : "Show more"} about ${book.title}`}
        order={order}
      />
    );
  };

  const booksOf = (key, order) => {
    if (loading || (live && !answer.books[key])) return <span className="gap" />;
    if (live) return pick(key, order, "live");
    return saved.map(({ title, answer: { books } }, index) => {
      if (!books[key]) return null;
      if (index === facing) return pick(key, order, title);
      return (
        <Book
          key={title}
          book={books[key]}
          onPress={() => onPickSaved(index)}
          label={`${books[key].title}: open the card for ${title}`}
          order={order}
        />
      );
    });
  };

  return (
    <>
      <div className={`shelf ${loading ? "shelf--searching" : ""} ${answer || loading ? "" : "shelf--spines"}`}>
        {BAYS.map(({ key, label }, index) => (
          <div className="bay" key={key}>
            <div className="bay__books">
              <Volumes side="left" volumes={VOLUMES[index][0]} />
              {booksOf(key, index)}
              <Volumes side="right" volumes={VOLUMES[index][1]} />
            </div>
            <div className="bay__edge"><span className="holder">{label}</span></div>
          </div>
        ))}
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
