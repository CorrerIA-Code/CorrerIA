import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import { APPS, casca, daCasca, doPainel, maquina, montar } from "../app/lib/apps.js";

test("o endereço do Home Assistant vira o do site", () => {
  assert.equal(doPainel("/app/correria_cronologia/evento/cal|1?x=2#y"), "/correria/cronologia/evento/cal|1?x=2#y");
  assert.equal(doPainel("/app/a1b2c3d4_ofertas_do_bairro"), "/correria/economia");
  assert.equal(doPainel("/app/correria_correria/rondas"), "/correria/rondas");
  assert.equal(doPainel("/hassio/ingress/local_memoria?aba=x"), "/correria/memoria?aba=x");
  for (const v of ["/app/x_outro", "/app/cronologia", "/config/zone", "https://x.exemplo/app/a_cronologia", "", null, "/app/a_cronologiax"]) assert.equal(doPainel(v), null, String(v));
});

test("cada app em /correria/<app>, e o CorrerIA na raiz", () => {
  assert.deepEqual(APPS.map((a) => casca(a.id)), ["/correria", "/correria/cronologia", "/correria/resolvia", "/correria/memoria", "/correria/gerencia", "/correria/inventaria", "/correria/economia", "/correria/odisseia"]);
  assert.deepEqual(daCasca("/correria"), { id: "correria", resto: "" });
  assert.deepEqual(daCasca("/correria/"), { id: "correria", resto: "" });
  assert.deepEqual(daCasca("/correria/rondas/x"), { id: "correria", resto: "/rondas/x" });
  assert.deepEqual(daCasca("/correria/economia"), { id: "economia", resto: "" });
  assert.deepEqual(daCasca("/correria/economia/item/a"), { id: "economia", resto: "/item/a" });
  assert.equal(daCasca("/correriax"), null);
  assert.equal(daCasca("/api"), null);
});

test("o endereço é o nome da pasta do módulo; o de antes, com o id gravado nas casas, leva ao de hoje", () => {
  const folders = fs.readdirSync(new URL("../../apps", import.meta.url), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
  assert.deepEqual(APPS.map((a) => a.address || a.id).sort(), folders.sort());
  assert.equal(doPainel("/correria/inventario"), "/correria/inventaria");
  assert.equal(doPainel("/correria/inventario/comodo/sala/zona/Sof%C3%A1?x=1#y"), "/correria/inventaria/comodo/sala/zona/Sof%C3%A1?x=1#y");
  assert.equal(doPainel("/app/correria_inventario/i/c3"), "/correria/inventaria/i/c3");
  for (const v of ["/correria/inventaria/i/c3", "/correria/inventarios", "/correria/economia", "/correria", "/correria/rondas/inventario"]) assert.equal(doPainel(v), null, v);
  for (const v of ["/correria/inventaria/i/c3", "/correria/inventario/i/c3"]) assert.deepEqual(daCasca(v), { id: "inventario", resto: "/i/c3" });
  for (const v of ["inventario", "inventaria"]) assert.deepEqual(montar({ segredo: "um", quais: [v] }).map((x) => x.id), ["inventario"]); // o SITE_QUAIS aceita os dois
});

test("a tela de cada app tem o formato que os apps conferem, e muda de um site para outro", () => {
  const a = montar({ segredo: "um" }), b = montar({ segredo: "outro" });
  for (const x of a) assert.match(x.tela, /^\/api\/hassio_ingress\/[A-Za-z0-9_-]{8,128}$/);
  assert.equal(new Set([...a, ...b].map((x) => x.tela)).size, 16);
  assert.equal(a.find((x) => x.id === "economia").url, "http://correria-ofertas-do-bairro:8099");
  for (const x of APPS) assert.match(maquina(x), /^[a-z0-9]+-[a-z-]+$/); // o nome de onde os apps tiram o /app/<slug>
  assert.deepEqual(montar({ segredo: "um", quais: ["memoria"], enderecos: { memoria: "http://127.0.0.1:1/" } }).map((x) => [x.id, x.url]), [["memoria", "http://127.0.0.1:1"]]);
});
