import { sourceMark } from "../lib/books";
import DateStamp from "./DateStamp";

const FEELING_MAX_LENGTH = 500;

const MODES = [
  { value: "flash", name: "Quick", help: "Usually 5 to 15 seconds" },
  { value: "deep", name: "Deep", help: "Same model, given longer to reason" },
];

function LoanCard({ card, onChange, onSubmit, engines, stamps, dateLines, loading, titleRef, submitRef }) {
  const ready = card.title.trim() && card.feeling.trim();
  const set = (field) => (event) => onChange({ ...card, [field]: event.target.value });

  const submit = (event) => {
    event.preventDefault();
    if (ready && !loading) onSubmit();
  };

  // The sentence reads as one line of thought: Enter sends it, Shift+Enter breaks the line.
  const sendOnEnter = (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
  };

  return (
    <form className="loan-card" onSubmit={submit}>
      <div className="loan-card__sentence">
        <div className="loan-card__title">
          <label htmlFor="title">I loved</label>
          <input
            id="title"
            ref={titleRef}
            value={card.title}
            onChange={set("title")}
            placeholder="a book you remember"
            maxLength={200}
            autoComplete="off"
            readOnly={loading}
            required
          />
          <span className="loan-card__mark" aria-hidden="true">{sourceMark(card.title)}</span>
        </div>
        <div className="loan-card__feeling">
          <label htmlFor="feeling">because</label>
          <textarea
            id="feeling"
            value={card.feeling}
            onChange={set("feeling")}
            onKeyDown={sendOnEnter}
            placeholder="what it left you with"
            rows={3}
            maxLength={FEELING_MAX_LENGTH}
            readOnly={loading}
            required
          />
        </div>
        {card.feeling.length > FEELING_MAX_LENGTH - 60 && (
          <p className="loan-card__count">{FEELING_MAX_LENGTH - card.feeling.length} characters left</p>
        )}
      </div>

      <div className="loan-card__dates" aria-hidden="true">
        {Array.from({ length: dateLines }, (_, line) => (
          <div className="loan-card__date" key={line}>
            {stamps[line] && <DateStamp key={stamps[line].id} stamp={stamps[line]} />}
          </div>
        ))}
      </div>

      <div className="loan-card__send">
        <fieldset className="modes" disabled={loading}>
          <legend className="visually-hidden">How long the model may reason</legend>
          {MODES.map(({ value, name, help }) => (
            <label className="mode" key={value}>
              <input
                type="radio"
                name="mode"
                value={value}
                checked={card.mode === value}
                onChange={set("mode")}
              />
              <span>
                <b>{name}</b>
                <small>{help}</small>
              </span>
            </label>
          ))}
        </fieldset>

        {Object.keys(engines).length > 1 && (
          <label className="engine">
            Model
            <select value={card.provider} onChange={set("provider")} disabled={loading}>
              <option value="auto">Automatic</option>
              {Object.entries(engines).map(([name, model]) => (
                <option key={name} value={name}>{model}</option>
              ))}
            </select>
          </label>
        )}

        <button className="send" type="submit" ref={submitRef} disabled={!ready || loading}>
          {loading ? "Finding three books" : "Find three books"}
        </button>
      </div>
    </form>
  );
}

export default LoanCard;
