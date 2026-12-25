import assert from "node:assert/strict";
import { test } from "node:test";
import { EXAMPLES } from "../src/data/examples.js";
import bindings from "../src/data/bindings.json" with { type: "json" };
import recorded from "../src/data/recorded.json" with { type: "json" };
import { callNumber, cleanDescription, openLibraryUrl, sourceMark } from "../src/lib/books.js";
import { OWN, editCard } from "../src/lib/card.js";
import { PLAIN_BINDING, pickColors } from "../src/lib/coverColors.js";

const pixels = (...runs) => runs.flatMap(([count, rgb]) => Array(count).fill([...rgb, 255]).flat());

test("the card's mark skips the article and copes with short or empty titles", () => {
  assert.equal(sourceMark("The Night Circus"), "NIG");
  assert.equal(sourceMark("1984"), "198");
  assert.equal(sourceMark("L'Étranger"), "LET");
  assert.equal(sourceMark("The"), "THE");
  assert.equal(sourceMark(""), "");
});

test("spine labels use the surname and the title's initial", () => {
  assert.equal(callNumber("The Ten Thousand Doors of January", "Alix E. Harrow"), "HAR t");
  assert.equal(callNumber("The Memory Police", "Yōko Ogawa"), "OGA m");
  assert.equal(callNumber("Beowulf", "Unknown author"), "--- b");
});

test("descriptions lose Open Library's markup, not their text", () => {
  assert.equal(
    cleanDescription("A *quiet* novel.\r\n\r\nSet in Maine. ([source][1])\r\n----------\r\nAlso in: [Box](x)"),
    "A quiet novel. Set in Maine."
  );
  assert.equal(cleanDescription("See [Dune](https://x.org) first."), "See Dune first.");
  assert.equal(cleanDescription("No description available."), "");
});

test("the Open Library link names the author only when it is known", () => {
  assert.match(openLibraryUrl({ title: "Emma", author: "Jane Austen" }), /q=Emma%20Jane%20Austen$/);
  assert.match(openLibraryUrl({ title: "Emma", author: "Unknown author" }), /q=Emma$/);
});

test("the cloth takes the cover's main colour and the text stays readable on it", () => {
  const dark = pickColors(pixels([80, [20, 24, 60]], [20, [220, 180, 40]]));
  assert.equal(dark.cloth, "rgb(20, 24, 60)");
  assert.equal(dark.band, "rgb(220, 180, 40)");
  assert.equal(dark.ink, "#ffffff");
  assert.equal(pickColors(pixels([50, [240, 238, 230]])).ink, "#14191a");
  assert.equal(pickColors([]), PLAIN_BINDING);
});

test("every example has a dated answer with a named model and three slots", () => {
  assert.deepEqual(recorded.map(({ title, feeling }) => ({ title, feeling })), EXAMPLES);
  for (const { recordedAt, answer } of recorded) {
    assert.match(recordedAt, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(answer.model);
    assert.deepEqual(Object.keys(answer.books), ["popular", "deep", "character"]);
  }
});

test("editing a saved card makes it the visitor's own, without the saved reason", () => {
  const saved = { title: "The Martian", feeling: "it stays funny", mode: "flash" };
  const after = (view, change) => editCard(view, saved, { ...saved, ...change });
  assert.deepEqual(after(2, { mode: "deep" }), { view: 2, card: { ...saved, mode: "deep" } });
  assert.deepEqual(after(2, { title: "D" }), { view: OWN, card: { ...saved, title: "D", feeling: "" } });
  assert.deepEqual(after(2, { feeling: "it" }), { view: OWN, card: { ...saved, feeling: "it" } });
  assert.deepEqual(after(OWN, { title: "D" }), { view: OWN, card: { ...saved, title: "D" } });
});

test("every saved cover has its colours stored, so the shelf is coloured on arrival", () => {
  const covers = recorded.flatMap(({ answer }) => Object.values(answer.books)).map((book) => book?.cover_url);
  for (const url of covers.filter(Boolean)) assert.ok(bindings[url], `no colours for ${url}`);
});
