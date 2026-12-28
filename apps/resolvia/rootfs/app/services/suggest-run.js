// O Comece por aqui escolhido pela IA: o pedido, um por vez, e o que ela disse por último.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { log } from "../shared/http.js";
import { DATA_DIR, ai } from "./context.js";

/** Comece por aqui: the AI picks where to start (the screen and, 2.101.0, the CorrerIA); one at a time. */
export function runSuggest(items) {
  if (!suggestRun) {
    suggestRun = ai
      .suggest(items)
      .then((out) => {
        suggestion.last = { at: Date.now(), picks: out.picks, provider: out.provider };
        saveSuggest();
        return suggestion.last;
      })
      .finally(() => {
        suggestRun = null;
      });
  }
  return suggestRun;
}
// the last pick of the AI (Sugestões › Comece por aqui), kept on disk so it survives a restart or an update
const SUGGEST_FILE = path.join(DATA_DIR, "sugestao_ia.json");
export const suggestion = { last: null };
try {
  const raw = JSON.parse(fs.readFileSync(SUGGEST_FILE, "utf8"));
  if (raw && Number.isFinite(raw.at) && Array.isArray(raw.picks)) suggestion.last = { at: raw.at, picks: raw.picks.filter((p) => p && typeof p.key === "string").slice(0, 10), provider: raw.provider || null };
} catch {
  /* none yet */
}
export function saveSuggest() {
  try {
    if (suggestion.last) fs.writeFileSync(SUGGEST_FILE, JSON.stringify(suggestion.last));
    else fs.rmSync(SUGGEST_FILE, { force: true });
  } catch (err) {
    log.warn(`Sugestão da IA: ${err.message}`);
  }
}
// a pick running: whoever opens Sugestões meanwhile sees "Pensando…" and gets the same answer
export let suggestRun = null;
