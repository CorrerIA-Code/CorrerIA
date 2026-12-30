// A janela da busca da Lista (14 dias atrás, 90 à frente).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { SEARCH_LIST, searchDialog } from "../frontend/src/screens/calendar/event-search.js";

describe("1.159.0: janelaBusca", () => {
  it("from the start of the day 14 days back to the end of the day 90 days ahead", () => {
    const { start, end } = searchDialog(new Date(2026, 11, 3, 10, 0));
    assert.deepEqual(start, new Date(2026, 10, 19));
    assert.deepEqual(end, new Date(2026, 11, 3 + 91));
    assert.equal(SEARCH_LIST, "dos últimos 14 dias aos próximos 90");
  });
});
