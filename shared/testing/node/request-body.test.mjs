// O corpo do pedido (shared/http.js): até o máximo, o que passa dele, o que não é JSON e quem vai embora no meio.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { readBody, readJson } from "../rootfs/app/shared/http.js";

/** Um pedido e a resposta dele, de mentira; send manda os pedaços e o fim. */
function fakeRequest() {
  const req = Object.assign(new EventEmitter(), { destroyed: false, destroy() { this.destroyed = true; } });
  const res = { req: { headers: {} }, writeHead(status) { this.status = status; }, end(body) { this.body = JSON.parse(body); } };
  const send = (...parts) => { for (const p of parts) req.emit("data", Buffer.from(p)); if (!req.destroyed) req.emit("end"); };
  return { req, res, send };
}
const BIG = { error: "grande" }, BAD = { error: "não é JSON" };

describe("the body of a request", () => {
  it("comes whole, up to the limit", async () => {
    const { req, send } = fakeRequest();
    const body = readBody(req, 6);
    send("abc", "def");
    assert.equal((await body).toString(), "abcdef");
  });

  it("too big: reads to the end, so the answer arrives; far too big: closes", async () => {
    const a = fakeRequest();
    const body = readBody(a.req, 6);
    a.send("abc", "defg", "h");
    await assert.rejects(body, { code: "too_big", message: "Arquivo grande demais" });
    assert.equal(a.req.destroyed, false);
    const b = fakeRequest();
    readBody(b.req, 6).catch(() => {});
    b.send("x".repeat(7), "x".repeat(18));
    assert.equal(b.req.destroyed, true);
  });

  it("as JSON: the answer for each problem goes out here", async () => {
    for (const [sent, body, status, answer] of [['{"a": 1}', { a: 1 }], ["null", null], ["{", undefined, 400, BAD], ['{"a": "xxxxxxxx"}', undefined, 413, BIG]]) {
      const { req, res, send } = fakeRequest();
      const reading = readJson(req, res, 12, BIG, BAD);
      send(sent);
      assert.deepEqual(await reading, body, sent);
      assert.deepEqual([res.status, res.body], [status, answer], sent);
    }
  });

  it("who goes away in the middle gets no answer, and nothing breaks", async () => {
    const { req, res } = fakeRequest();
    const reading = readJson(req, res, 12, BIG, BAD);
    req.emit("error", new Error("aborted"));
    assert.equal(await reading, undefined);
    assert.equal(res.status, undefined);
  });
});
