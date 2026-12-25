/** The card in view: the index of a saved sentence, or OWN for the visitor's card. */
export const OWN = "own";

/**
 * Applies an edit. Touching the sentence of a saved card makes it the visitor's own, and a new title
 * on a saved card drops the saved reason, which was written about another book.
 */
export function editCard(view, card, next) {
  const newTitle = next.title !== card.title;
  if (view === OWN || (!newTitle && next.feeling === card.feeling)) return { view, card: next };
  return { view: OWN, card: newTitle ? { ...next, feeling: "" } : next };
}
