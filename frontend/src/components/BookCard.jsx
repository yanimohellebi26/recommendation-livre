import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { BookOpen, ExternalLink, X } from "lucide-react";

function BookCard({ book, label, tone = "warm", insight, index = 0 }) {
  const [expanded, setExpanded] = useState(false);

  const close = useCallback(() => setExpanded(false), []);

  useEffect(() => {
    if (!expanded) return;
    const onKey = (e) => e.key === "Escape" && close();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [expanded, close]);

  if (!book) {
    return (
      <article className="book-card book-card--empty">
        <BookOpen size={32} strokeWidth={1.2} />
        <p>{label ? `No ${label.toLowerCase()} found this time.` : "No book found this time."}</p>
      </article>
    );
  }

  const openLibraryUrl = `https://openlibrary.org/search?q=${encodeURIComponent(book.title || "")}`;
  const animDelay = `${index * 150}ms`;
  const description = book.description || "No description available.";

  const cardContent = (isOverlay) => (
    <>
      <div className="book-card__cover-zone">
        <div className="book-card__cover-wrapper">
          {book.cover_url ? (
            <img
              className="book-card__cover"
              src={book.cover_url}
              alt={`Cover of ${book.title}`}
              loading="lazy"
            />
          ) : (
            <div className="book-card__cover-fallback">
              <span className="book-card__cover-title">{book.title}</span>
              <span className="book-card__cover-author">{book.author || "Unknown"}</span>
            </div>
          )}
          <div className="book-card__spine" aria-hidden="true" />
        </div>
        {label && <span className="book-card__badge">{label}</span>}
      </div>

      <div className="book-card__content">
        <h3 className="book-card__title">{book.title || "Unknown title"}</h3>
        <p className="book-card__meta">
          {book.author || "Unknown author"} &middot; {book.year || "Unknown year"}
        </p>
        {book.verified === false && (
          <p className="book-card__unverified">
            Not verified on Open Library: these details come from the model.
          </p>
        )}
        <p className={isOverlay ? "book-card__description book-card__description--full" : "book-card__description"}>
          {description}
        </p>
        {!isOverlay && description.length > 120 && (
          <button
            className="book-card__read-more"
            onClick={(e) => {
              e.stopPropagation();
              setExpanded(true);
            }}
            type="button"
          >
            ... read more
          </button>
        )}
      </div>

      {insight && (
        <div className="book-card__insights">
          {insight.confidence != null && (
            <div className="insight-match">
              <div className="insight-match__bar">
                <div
                  className="insight-match__fill"
                  style={{ width: `${insight.confidence}%` }}
                />
              </div>
              <span className="insight-match__label">{insight.confidence}% match</span>
            </div>
          )}

          {insight.hook && (
            <div className="insight-block">
              <span className="insight-block__label">The Hook</span>
              <p className="insight-block__text">{insight.hook}</p>
            </div>
          )}

          {insight.why_match && (
            <div className="insight-block">
              <span className="insight-block__label">Why It Matches</span>
              <p className="insight-block__text">{insight.why_match}</p>
            </div>
          )}

          {insight.reading_mood && (
            <div className="insight-block">
              <span className="insight-block__label">Perfect For</span>
              <p className="insight-block__text">{insight.reading_mood}</p>
            </div>
          )}
        </div>
      )}

      <a
        className="book-card__link"
        href={openLibraryUrl}
        target="_blank"
        rel="noreferrer"
        onClick={(e) => e.stopPropagation()}
      >
        <ExternalLink size={12} />
        <span>Explore on Open Library</span>
      </a>
    </>
  );

  return (
    <>
      <article
        className={`book-card book-card--${tone}`}
        style={{ animationDelay: animDelay }}
      >
        {cardContent(false)}
      </article>

      {expanded &&
        createPortal(
          <div className="card-overlay" onClick={close}>
            <div
              className={`card-overlay__panel book-card--${tone}`}
              onClick={(e) => e.stopPropagation()}
              role="dialog"
              aria-modal="true"
              aria-label={`Full details for ${book.title}`}
            >
              <button
                className="card-overlay__close"
                onClick={close}
                type="button"
                aria-label="Close"
              >
                <X size={18} />
              </button>
              {cardContent(true)}
            </div>
          </div>,
          document.body
        )}
    </>
  );
}

export default BookCard;
