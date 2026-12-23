const ARTICLES = /^(the|an?|le|la|les|une?|l['’])\s*(?=\S)/i;

const letters = (text) =>
  (text || "").normalize("NFD").replace(/[^\p{L}\p{N} ]/gu, "").trim();

/** Three letters for the book being asked about, as on a library card: "The Night Circus" -> "NIG". */
export function sourceMark(title) {
  const clean = letters((title || "").trim().replace(/^(the|an?|les?|la|une?)\s+(?=\S)/i, ""));
  return clean.replace(/ /g, "").slice(0, 3).toUpperCase();
}

/** Spine label: three letters of the surname, then the title's initial. "Laini Taylor" -> "TAY s". */
export function callNumber(title, author) {
  const known = author && !/^unknown/i.test(author) ? letters(author) : "";
  const surname = (known.split(/\s+/).pop() || "").slice(0, 3).toUpperCase();
  const initial = letters((title || "").trim().replace(ARTICLES, "")).slice(0, 1).toLowerCase();
  return [surname || "---", initial].filter(Boolean).join(" ");
}

/** Open Library descriptions carry wiki links, source notes and hard line breaks. */
export function cleanDescription(text) {
  if (!text || text === "No description available.") return "";
  return text
    .split(/\r?\n\s*-{4,}/)[0]
    .replace(/\(?\[source\]\s*(\[\d+\]|\([^)]*\))\)?/gi, "")
    .replace(/\[([^\]]+)\](\[\d+\]|\([^)]*\))/g, "$1")
    .replace(/^\s*\[\d+\]:.*$/gm, "")
    .replace(/[*_]{1,3}(\S[^*_]*)[*_]{1,3}/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

/** Same title, same volume: thickness and height are stable, and long titles get a thicker spine. */
export function spineSize(title = "") {
  let hash = 7;
  for (const char of title) hash = (hash * 31 + char.codePointAt(0)) % 9973;
  return {
    width: (title.length > 24 ? 60 : 48) + (hash % 9),
    height: 86 + (hash % 5) * 3, // percentage of the shelf's height
  };
}

export function openLibraryUrl({ title, author }) {
  const known = author && !/^unknown/i.test(author) ? ` ${author}` : "";
  return `https://openlibrary.org/search?q=${encodeURIComponent(`${title}${known}`)}`;
}
