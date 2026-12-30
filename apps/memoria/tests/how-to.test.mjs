// As folhas para o ResolvIA e o CronologIA escolherem (homeSheets e a rota). Casa inventada.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { homeSheets } from "../rootfs/app/integrations/shared-now.js";
import { photoMark } from "../rootfs/app/helpers/links.js";
import { close, enable, until } from "./_server.mjs";

const PHOTO = photoMark("ab12cd3h");
const home = {
  blocks: [
    { id: "b1", name: "Casa", color: "azul" },
    { id: "b2", name: "Velho", archived: 5 },
    { id: "b3", name: "Segredo", so: "u-beto" },
  ],
  pages: [
    { id: "p1", block: "b1", updated: 10, text: "**Limpar o filtro**\n1. Desligue" },
    { id: "p2", block: "b1", updated: 30, text: `${PHOTO}\n☐ Trocar a pilha\nabra a tampa` },
    { id: "p3", block: "b1", updated: 40, text: "  \n" },
    { id: "p4", block: "b2", updated: 50, text: "Do arquivado" },
    { id: "p5", block: "sumiu", updated: 60, text: "Sem bloco" },
    { id: "p6", block: "b1", updated: 5, text: PHOTO },
  ],
};

test("folhasDaCasa: a mudada por último primeiro, com o título limpo, o bloco e quantas fotos", () => {
  assert.deepEqual(homeSheets(home), [
    { id: "p2", titulo: "Trocar a pilha", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 1 },
    { id: "p1", titulo: "Limpar o filtro", bloco: "Casa", bloco_id: "b1", cor: "azul" },
    { id: "p6", titulo: "Folha sem título", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 1 },
  ]);
  assert.equal(homeSheets(home, "p4")[0].titulo, "Do arquivado", "pelo id, também a de um bloco arquivado");
  assert.deepEqual(homeSheets(home, "p5"), []);
  assert.deepEqual(homeSheets({}), []);
  const many = { blocks: [{ id: "b", name: "Receitas" }], pages: Array.from({ length: 3000 }, (_, i) => ({ id: `f${i}`, block: "b", text: `Folha ${i}`, updated: i })) };
  assert.deepEqual([homeSheets(many).length, homeSheets(many).at(-1).titulo], [3000, "Folha 0"], "a casa toda, também a que ninguém muda há anos");
});

test("a rota das folhas: com a chave, sem as dos blocos Só eu vejo; o arquivo diz a rota e o caminho", async () => {
  const c = await enable({ version: 1, blocks: home.blocks, pages: home.pages.filter((p) => p.id !== "p5").concat({ id: "p7", block: "b3", updated: 90, text: "Senha do cofre" }) });
  try {
    const file = path.join(c.share, "integracao.json");
    await until(() => fs.existsSync(file));
    const i = JSON.parse(fs.readFileSync(file, "utf8"));
    assert.equal(i.folhas, "/api/integracao/folhas");
    assert.equal(i.abre_folha, "/folha/");
    const asks = (q = "", key = i.chave, init = {}) => fetch(`${c.url}${i.folhas}${q}`, { ...init, headers: { authorization: `Bearer ${key}` } });
    const r = await (await asks()).json();
    assert.deepEqual(r.folhas.map((f) => f.titulo), ["Trocar a pilha", "Limpar o filtro", "Folha sem título"]);
    assert.ok(!JSON.stringify(r).includes("cofre") && !JSON.stringify(r).includes("Segredo"));
    assert.deepEqual((await (await asks("?id=p7")).json()).folhas, [], "nem pelo id");
    assert.equal((await (await asks("?id=p1")).json()).folhas.length, 1);
    assert.equal((await asks("", "outra")).status, 401);
    assert.equal((await asks("?id=../x")).status, 400);
    assert.equal((await asks("", i.chave, { method: "POST" })).status, 405);
  } finally {
    await close();
  }
});
