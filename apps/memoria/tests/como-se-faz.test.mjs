// As folhas para o ResolvIA e o CronologIA escolherem (folhasDaCasa e a rota). Casa inventada.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { folhasDaCasa } from "../rootfs/app/integrations/integracao.js";
import { marcaDaFoto } from "../rootfs/app/helpers/links.js";
import { fechar, ligar, ate } from "./_servidor.mjs";

const FOTO = marcaDaFoto("ab12cd3h");
const casa = {
  blocks: [
    { id: "b1", name: "Casa", color: "azul" },
    { id: "b2", name: "Velho", archived: 5 },
    { id: "b3", name: "Segredo", so: "u-beto" },
  ],
  pages: [
    { id: "p1", block: "b1", updated: 10, text: "**Limpar o filtro**\n1. Desligue" },
    { id: "p2", block: "b1", updated: 30, text: `${FOTO}\n☐ Trocar a pilha\nabra a tampa` },
    { id: "p3", block: "b1", updated: 40, text: "  \n" },
    { id: "p4", block: "b2", updated: 50, text: "Do arquivado" },
    { id: "p5", block: "sumiu", updated: 60, text: "Sem bloco" },
    { id: "p6", block: "b1", updated: 5, text: FOTO },
  ],
};

test("folhasDaCasa: a mudada por último primeiro, com o título limpo, o bloco e quantas fotos", () => {
  assert.deepEqual(folhasDaCasa(casa), [
    { id: "p2", titulo: "Trocar a pilha", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 1 },
    { id: "p1", titulo: "Limpar o filtro", bloco: "Casa", bloco_id: "b1", cor: "azul" },
    { id: "p6", titulo: "Folha sem título", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 1 },
  ]);
  assert.equal(folhasDaCasa(casa, "p4")[0].titulo, "Do arquivado", "pelo id, também a de um bloco arquivado");
  assert.deepEqual(folhasDaCasa(casa, "p5"), []);
  assert.deepEqual(folhasDaCasa({}), []);
});

test("a rota das folhas: com a chave, sem as dos blocos Só eu vejo; o arquivo diz a rota e o caminho", async () => {
  const c = await ligar({ version: 1, blocks: casa.blocks, pages: casa.pages.filter((p) => p.id !== "p5").concat({ id: "p7", block: "b3", updated: 90, text: "Senha do cofre" }) });
  try {
    const arq = path.join(c.share, "integracao.json");
    await ate(() => fs.existsSync(arq));
    const i = JSON.parse(fs.readFileSync(arq, "utf8"));
    assert.equal(i.folhas, "/api/integracao/folhas");
    assert.equal(i.abre_folha, "/folha/");
    const pede = (q = "", chave = i.chave, init = {}) => fetch(`${c.url}${i.folhas}${q}`, { ...init, headers: { authorization: `Bearer ${chave}` } });
    const r = await (await pede()).json();
    assert.deepEqual(r.folhas.map((f) => f.titulo), ["Trocar a pilha", "Limpar o filtro", "Folha sem título"]);
    assert.ok(!JSON.stringify(r).includes("cofre") && !JSON.stringify(r).includes("Segredo"));
    assert.deepEqual((await (await pede("?id=p7")).json()).folhas, [], "nem pelo id");
    assert.equal((await (await pede("?id=p1")).json()).folhas.length, 1);
    assert.equal((await pede("", "outra")).status, 401);
    assert.equal((await pede("?id=../x")).status, 400);
    assert.equal((await pede("", i.chave, { method: "POST" })).status, 405);
  } finally {
    await fechar();
  }
});
