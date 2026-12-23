// Asks the live API for the three example sentences and saves its answers, unedited, with the date.
// The interface shows them, labelled as recorded, when the API is down or out of quota.
//   node scripts/record-examples.mjs [api-url]      (three paid model calls)
import { writeFile } from "node:fs/promises";
import { EXAMPLES } from "../src/data/examples.js";

const api = process.argv[2] || "https://bookbot-api.vercel.app";

async function record({ title, feeling }) {
  const response = await fetch(`${api}/chatbot/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, feeling, mode: "flash", provider: "auto" }),
    signal: AbortSignal.timeout(60000),
  });
  if (!response.ok) throw new Error(`${title}: HTTP ${response.status}`);
  const answer = await response.json();
  console.log(title, "->", Object.values(answer.books).map((book) => book?.title).join(" | "));
  return { title, feeling, recordedAt: new Date().toISOString().slice(0, 10), answer };
}

const recorded = await Promise.all(EXAMPLES.map(record));
await writeFile(new URL("../src/data/recorded.json", import.meta.url), `${JSON.stringify(recorded, null, 2)}\n`);
