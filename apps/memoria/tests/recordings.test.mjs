// MemorIA: o som que chega aos poucos, as partes cortadas no silêncio, o Gemini do CorrerIA que separa as vozes, a folha com o resumo, o que fazer e
// quem falou o quê, e o som que sai do disco no fim.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { kept, tmpDir } from "./_helpers.mjs";
import { hubWithVoices } from "./_central.mjs";
import { until, close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";
import { AI, readSaved } from "../rootfs/app/ai/ai.js";
import { Correria } from "../rootfs/app/shared/correria.js";
import { validDay, makeFromSheet, todoRow, rowWent, buildSheet } from "../rootfs/app/ai/conversation-page.js";
import { BYTES_S, Recordings, NOTHING_HEARD, withNames, whereToCut, toAi, viaCorreria } from "../rootfs/app/data/recordings.js";
import { appsDialogs } from "../rootfs/app/integrations/app-windows.js";
import { noticeFor } from "../rootfs/app/services/private.js";
import { Store } from "../rootfs/app/data/store.js";

const hubs = [];
after(async () => {
  for (const c of hubs) await c.close();
  await close();
});
const nothingVal = { info() {}, warn() {}, error() {} };

/** Som de `s` segundos: um tom, com silêncio nos trechos [de, ate]. */
function sound(s, silences = []) {
  const b = Buffer.alloc(Math.round(s * 16000) * 2);
  for (let i = 0; i < b.length / 2; i++) {
    const t = i / 16000;
    if (!silences.some(([a, z]) => t >= a && t < z)) b.writeInt16LE(Math.round(Math.sin(i / 7) * 9000), i * 2);
  }
  return b;
}

const RESPONSE = { titulo: "Consulta da Ana", resumo: "- Garganta inflamada.", nomes: { "1|0": "Médica", "1|1": "Ana", "2|0": "Médica" }, fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }] };

/** As gravações com vozes e IA inventadas. */
function build(change = {}) {
  const g = { dir: path.join(tmpDir("memoria-grav-"), "gravacoes"), partes: [], lidos: [], folhas: [], mudou: 0, t: 1_800_000_000_000, max: 10, falha: null };
  g.abre = () =>
    (g.app = new Recordings({
      dir: g.dir, log: nothingVal, livre: () => 1e12, esperas: [0], agora: () => g.t, mudou: () => g.mudou++,
      vozes: { segundos: () => g.max, escrever: async (pcm) => { g.partes.push(pcm.length / BYTES_S); if (g.falha) throw g.falha(g.partes.length); return [{ voz: 0, texto: `Parte ${g.partes.length}.` }, { voz: 1, texto: "Certo." }]; } },
      resumir: async (text) => { g.lidos.push(text); if (g.falhaResumo) throw g.falhaResumo; return RESPONSE; },
      criar: (block, texts, who) => { g.folhas.push({ bloco: block, textos: texts, quem: who }); return `folha${g.folhas.length}`; },
      ...change,
    }));
  g.abre();
  g.infoCard = (id) => JSON.parse(fs.readFileSync(path.join(g.dir, `${id}.json`), "utf8"));
  g.temSom = (id) => fs.existsSync(path.join(g.dir, `${id}.pcm`));
  g.grava = (b) => { const { id } = g.app.comecar({ bloco: "b1", uid: "u-ana", quem: "Ana" }); if (b) g.app.som(id, 0, b); return id; };
  return g;
}
const error = (code, message = "O Google não respondeu.") => Object.assign(new Error(message), { code });

describe("a folha de uma conversa", () => {
  const SHEET = buildSheet({ titulo: "Consulta da Ana", resumo: "- Garganta inflamada.", fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }, { texto: "Tomar o xarope", data: "", hora: "" }, { texto: "Marcar o exame", data: "2027-01-04", hora: "" }], falas: [{ nome: "Médica", texto: "Bom dia." }, { nome: "Ana", texto: "Oi." }] });

  it("sai com o resumo, o que fazer e quem falou o quê, e as linhas voltam a ser lidas", () => {
    assert.equal(SHEET, "Consulta da Ana\n\n**Resumo**\n- Garganta inflamada.\n\n**O que fazer**\n☐ Voltar na consulta: 08/01/2027 às 15:30\n☐ Tomar o xarope\n☐ Marcar o exame: 04/01/2027\n\n**Quem falou o quê**\n**Médica:** Bom dia.\n**Ana:** Oi.");
    assert.deepEqual(makeFromSheet(SHEET), [
      { n: 6, linha: "Voltar na consulta: 08/01/2027 às 15:30", nome: "Voltar na consulta", data: "2027-01-08", hora: "15:30", feito: false, foi: "" },
      { n: 7, linha: "Tomar o xarope", nome: "Tomar o xarope", data: "", hora: "", feito: false, foi: "" },
      { n: 8, linha: "Marcar o exame: 04/01/2027", nome: "Marcar o exame", data: "2027-01-04", hora: "", feito: false, foi: "" },
    ]);
  });

  it("sem nada a fazer, sem a seção; uma folha qualquer não tem linhas", () => {
    assert.equal(buildSheet({ titulo: "Aula", resumo: "- Verbos." }), "Aula\n\n**Resumo**\n- Verbos.");
    for (const t of ["", null, "Lista\n☐ Leite", "O que fazer\n\n☐ longe do título"]) assert.deepEqual(makeFromSheet(t), []);
    assert.equal(makeFromSheet("o que fazer\n☑ Ligar\n☐ Pagar: 31/02/2027 às 10:00").map((x) => `${x.nome}|${x.data}|${x.hora}|${x.feito}`).join(";"), "Ligar|||true;Pagar|||false", "escrita à mão vale; um dia que não existe, não");
  });

  it("a linha que foi para outro app fica marcada e diz para onde", () => {
    const t = rowWent(SHEET, 6, "Voltar na consulta: 08/01/2027 às 15:30", "evento");
    assert.match(t, /^☑ Voltar na consulta: 08\/01\/2027 às 15:30 \(na agenda\)$/m);
    assert.deepEqual(makeFromSheet(t)[0], { n: 6, linha: "Voltar na consulta: 08/01/2027 às 15:30 (na agenda)", nome: "Voltar na consulta", data: "2027-01-08", hora: "15:30", feito: true, foi: "na agenda" });
    assert.match(rowWent(`Nova linha\n${SHEET}`, 7, "Tomar o xarope", "remedio"), /^☑ Tomar o xarope \(nos remédios\)$/m, "uma linha nova em cima não atrapalha");
    assert.equal(rowWent(SHEET, 6, "Outra coisa", "item"), null, "mudou em outro aparelho");
  });

  it("dias e horas conferidos", () => {
    assert.equal(validDay("2027-02-29"), false);
    assert.equal(validDay("2028-02-29"), true);
    assert.equal(todoRow({ texto: "Ligar", hora: "10:00" }), "Ligar", "hora sem dia não diz nada");
  });
});

describe("o que a IA diz da conversa", () => {
  it("conferido: os nomes das vozes, os dias, os tópicos", () => {
    const r = readSaved({
      titulo: " **Consulta**  da Ana ", resumo: "* Um.\n\n2) Dois.\r\n- Três.",
      vozes: ["1 | 0 | Médica:", "Parte 2 | Voz 1 | Ana", "lixo", 7], fazer: "- Voltar | 2027-01-08 | 15:30\nPagar | amanhã | 10:00\n| 2027-01-01 |\n1. Levar o exame | 2027-01-05 | cedo",
    });
    assert.deepEqual(r, {
      titulo: "Consulta da Ana", resumo: "- Um.\n- Dois.\n- Três.", nomes: { "1|0": "Médica", "2|1": "Ana" },
      fazer: [{ texto: "Voltar", data: "2027-01-08", hora: "15:30" }, { texto: "Pagar", data: "", hora: "" }, { texto: "Levar o exame", data: "2027-01-05", hora: "" }],
    });
    const doses = readSaved({ titulo: "Consulta", resumo: "1.5 ml de dipirona se tiver febre\n2. Voltar em 15 dias", fazer: ["2.5 ml de xarope à noite"] });
    assert.deepEqual([doses.resumo, doses.fazer[0].texto], ["- 1.5 ml de dipirona se tiver febre\n- Voltar em 15 dias", "2.5 ml de xarope à noite"], "a dose não é o número da linha");
    const many = Array.from({ length: 55 }, (_, i) => `Pedir o orçamento ${i + 1} | | `);
    assert.equal(readSaved({ titulo: "Reunião", resumo: "b", fazer: many }).fazer.length, 55, "nada do que foi combinado some");
    for (const d of [null, {}, { titulo: "x" }, { resumo: "x" }]) assert.throws(() => readSaved(d), { code: "formato" });
    assert.deepEqual(readSaved({ titulo: "a", resumo: "b" }).fazer, []);
  });

  it("sem o Home Assistant, diz", async () => {
    await assert.rejects(new AI({ ha: { ready: false }, log: nothingVal }).gravada("x", new Date()), { code: "no_ai" });
  });

  it("as falas seguidas da mesma pessoa ficam juntas; a voz sem nome é Pessoa", () => {
    const parts = [[{ voz: 0, texto: "Oi." }, { voz: 1, texto: "Olá." }], [{ voz: 0, texto: "Então." }, { voz: 0, texto: "Tchau." }, { voz: 2, texto: "Até." }]];
    assert.deepEqual(withNames(parts, { "1|0": "Médica", "1|1": "Ana", "2|0": "Ana" }), [{ nome: "Médica", texto: "Oi." }, { nome: "Ana", texto: "Olá. Então. Tchau." }, { nome: "Pessoa 1", texto: "Até." }]);
    assert.deepEqual(withNames(parts).map((f) => f.nome), ["Pessoa 1", "Pessoa 2", "Pessoa 3", "Pessoa 4"], "a Voz 0 de outra parte pode ser outra pessoa");
    const oneGap = withNames([[{ voz: 0, texto: "Oi." }, { voz: 1, texto: "Olá." }, { voz: 2, texto: "Vamos." }]], { "1|0": "Pessoa 1", "1|2": "Pessoa 2" });
    assert.deepEqual(oneGap.map((f) => f.nome), ["Pessoa 1", "Pessoa 3", "Pessoa 2"], "a que a IA esqueceu não vira a mesma pessoa de outra voz");
    assert.equal(toAi(parts), "[Parte 1]\nVoz 0: Oi.\nVoz 1: Olá.\n\n[Parte 2]\nVoz 0: Então.\nVoz 0: Tchau.\nVoz 2: Até.");
  });
});

describe("as gravações", () => {
  it("o corte cai no silêncio perto do fim da parte", () => {
    assert.equal(whereToCut(sound(5), 10 * BYTES_S), 5 * BYTES_S, "cabe inteira");
    const cutoff = whereToCut(sound(14, [[7, 7.8]]), 10 * BYTES_S) / BYTES_S;
    assert.ok(cutoff > 7 && cutoff < 7.8, `no silêncio (${cutoff})`);
    assert.equal(whereToCut(sound(14, [[7, 7.8]]), 10 * BYTES_S) % 2, 0);
  });

  it("do começo ao fim: as partes, a folha e o som apagado", async () => {
    const g = build();
    const id = g.grava(sound(14, [[7, 7.8]]));
    assert.deepEqual(g.app.lista(), [{ id, bloco: "b1", uid: "u-ana", quem: "Ana", em: g.t, estado: "gravando", segundos: 14 }]);
    g.app.escrever(id);
    g.app.escrever(id); // dois toques: uma vez só
    assert.equal(g.app.lista()[0].estado, "escrevendo");
    await g.app.fila;
    assert.equal(g.partes.length, 2);
    assert.ok(Math.abs(g.partes[0] + g.partes[1] - 14) < 0.001, "nada do som se perde no corte");
    assert.match(g.lidos[0], /^\[Parte 1\]\nVoz 0: Parte 1\./);
    assert.deepEqual(g.folhas.map((f) => [f.bloco, f.quem, f.textos.length]), [["b1", "Ana", 1]]);
    assert.match(g.folhas[0].textos[0], /^Consulta da Ana\n[^]*\*\*Médica:\*\* Parte 1\.\n\*\*Ana:\*\* Certo\.\n\*\*Médica:\*\* Parte 2\.\n\*\*Pessoa 1:\*\* Certo\.$/);
    assert.equal(g.temSom(id), false, "o som saiu do disco");
    assert.deepEqual(g.app.lista()[0], { id, bloco: "b1", uid: "u-ana", quem: "Ana", em: g.t, estado: "pronta", segundos: 14, page: "folha1", nome: "Consulta da Ana" });
    assert.equal("falas" in g.infoCard(id), false, "nem o que foi dito fica na ficha");
    g.t += 47 * 3600000;
    g.app.olhar();
    assert.equal(g.app.lista().length, 1);
    g.t += 2 * 3600000;
    g.app.olhar();
    assert.deepEqual([g.app.lista(), fs.readdirSync(g.dir)], [[], []], "a que ninguém abriu em 2 dias sai do Agora");
  });

  it("os pedaços: repetido fica por cima, faltando diz quanto tem, sem passar das horas escolhidas", () => {
    const g = build();
    const id = g.grava(sound(2));
    assert.deepEqual(g.app.som(id, 2 * BYTES_S, sound(1)), { tem: 3 * BYTES_S });
    assert.deepEqual(g.app.som(id, 2 * BYTES_S, sound(1)), { tem: 3 * BYTES_S }, "a resposta que se perdeu");
    assert.throws(() => g.app.som(id, 5 * BYTES_S, sound(1)), (e) => e.code === "falta" && e.tem === 3 * BYTES_S);
    for (const pos of [-2, 1, NaN]) assert.throws(() => g.app.som(id, pos, sound(1)), { code: "invalid_format" });
    assert.throws(() => g.app.som(id, 0, Buffer.alloc(3)), { code: "invalid_format" });
    fs.truncateSync(path.join(g.dir, `${id}.pcm`), (2 * 3600 + 60) * BYTES_S);
    assert.throws(() => g.app.som(id, (2 * 3600 + 60) * BYTES_S, sound(1)), { code: "too_big" });
    g.app.horas = () => 4;
    assert.equal(g.app.som(id, (2 * 3600 + 60) * BYTES_S, sound(1)).tem, (2 * 3600 + 61) * BYTES_S, "com 4 horas, a mesma continua");
    assert.throws(() => g.app.som("outra", 0, sound(1)), { code: "gone" });
  });

  it("sem som há 1 minuto: parou; o celular que volta continua a mesma; e dá para escrever a que parou", async () => {
    const g = build();
    const id = g.grava(sound(3));
    g.t += 40000;
    g.app.olhar();
    assert.equal(g.app.lista()[0].estado, "gravando");
    g.t += 40000;
    g.app.olhar();
    assert.equal(g.infoCard(id).estado, "parada");
    g.app.som(id, 3 * BYTES_S, sound(1));
    assert.equal(g.app.lista()[0].estado, "gravando");
    g.app.som(id, 4 * BYTES_S, sound(59));
    assert.equal(g.infoCard(id).segundos, 63, "a ficha no disco a cada minuto");
    g.abre();
    assert.equal(g.app.lista()[0].estado, "parada", "o app reiniciou no meio");
    g.max = 390;
    g.app.escrever(id);
    await g.app.fila;
    assert.equal(g.app.lista()[0].estado, "pronta");
    assert.throws(() => g.app.som(id, 0, sound(1)), { code: "gone" }, "já terminou");
  });

  it("a falha de passagem tenta de novo; a outra diz o porquê, e o Tentar de novo não paga a parte já escrita", async () => {
    const g = build();
    g.falha = (n) => (n === 2 ? error("central_fora") : n >= 3 && g.quebrado ? error("limite", "Os pedidos de hoje acabaram.") : null);
    g.app.vozes.escrever = async (pcm) => { g.partes.push(pcm.length); const e = g.falha(g.partes.length); if (e) throw e; return [{ voz: 0, texto: `Parte ${g.partes.length}.` }]; };
    g.quebrado = true;
    const id = g.grava(sound(14, [[7, 7.8]]));
    g.app.escrever(id);
    await g.app.fila;
    assert.equal(g.partes.length, 3, "a 1ª, a 2ª que não respondeu e a 2ª de novo");
    assert.deepEqual([g.app.lista()[0].estado, g.app.lista()[0].erro], ["falhou", "Os pedidos de hoje acabaram."]);
    assert.equal(g.temSom(id), true, "o som espera");
    g.quebrado = false;
    g.app.escrever(id);
    await g.app.fila;
    assert.equal(g.partes.length, 4, "só a parte que faltava");
    assert.equal(g.app.lista()[0].estado, "pronta");
    assert.match(g.folhas[0].textos[0], /Parte 1\. *\n?[^]*Parte 4\./);
  });

  it("a IA do resumo falhou: o que foi dito fica na ficha, sem o som; um erro sem nome não mostra o de dentro", async () => {
    const g = build();
    g.falhaResumo = error("ai_failed", "A IA não respondeu.");
    const id = g.grava(sound(3));
    g.app.escrever(id);
    await g.app.fila;
    assert.deepEqual([g.app.lista()[0].erro, g.temSom(id), g.infoCard(id).falas.length], ["A IA não respondeu.", false, 1]);
    g.falhaResumo = new Error("TypeError lá dentro");
    g.app.escrever(id);
    await g.app.fila;
    assert.equal(g.app.lista()[0].erro, "Não consegui escrever a folha. Tente de novo.");
    g.falhaResumo = null;
    g.app.escrever(id);
    await g.app.fila;
    assert.deepEqual([g.app.lista()[0].estado, g.partes.length, "erro" in g.app.lista()[0]], ["pronta", 1, false]);
  });

  it("o app fechou no meio da escrita: ao abrir, continua da parte seguinte", async () => {
    const g = build();
    const id = g.grava(sound(14, [[7, 7.8]]));
    let release;
    g.app.vozes.escrever = (pcm) => (g.partes.push(pcm.length), g.partes.length === 1 ? [{ voz: 0, texto: "Primeira." }] : new Promise((ok) => (release = ok)));
    g.app.escrever(id);
    await until(() => g.partes.length === 2);
    assert.deepEqual([g.app.lista()[0].parte, g.app.lista()[0].partes], [1, 2]);
    const stale = g.app;
    g.abre();
    stale.itens = []; // o app de antes acabou
    release([]);
    await stale.fila;
    g.app.resume();
    g.app.resume();
    await g.app.fila;
    assert.equal(g.partes.length, 3);
    assert.match(g.folhas[0].textos[0], /Primeira\. *[^]*Parte 3\./);
    assert.equal(g.folhas.length, 1);
  });

  it("apagada no meio: nada nasce; sem fala: diz; som curto: diz; apagar de novo não quebra", async () => {
    const g = build();
    const id = g.grava(sound(3));
    let release;
    g.app.vozes.escrever = () => new Promise((ok) => (release = ok));
    g.app.escrever(id);
    await until(() => release);
    g.app.apagar(id);
    g.app.apagar(id);
    release([{ voz: 0, texto: "Oi." }]);
    await g.app.fila;
    assert.deepEqual([g.folhas, fs.readdirSync(g.dir)], [[], []]);
    g.app.vozes.escrever = async () => [];
    const change = g.grava(sound(3));
    g.app.escrever(change);
    await g.app.fila;
    assert.equal(g.app.lista()[0].erro, NOTHING_HEARD);
    assert.throws(() => g.app.escrever(g.grava(sound(1))), /Não ouvi nada/);
  });

  it("sem o CorrerIA que separa as vozes, ou sem espaço, não começa", () => {
    const g = build();
    g.max = 0;
    assert.throws(() => g.app.comecar({ bloco: "b1" }), { code: "sem_central" });
    g.max = 390;
    g.app.livre = () => 100 * 1024 * 1024;
    assert.throws(() => g.app.comecar({ bloco: "b1" }), { code: "sem_espaco" });
    const real = new Recordings({ dir: g.dir, log: nothingVal, vozes: { segundos: () => 1 } });
    assert.ok(real.livre() > 0, "o espaço do disco de verdade");
  });

  it("ao abrir: a ficha estragada e o som sem ficha não derrubam nem ficam", () => {
    const g = build();
    fs.writeFileSync(path.join(g.dir, "abcdefabcdef.json"), "{cortada");
    fs.writeFileSync(path.join(g.dir, "0123456789ab.pcm"), "x");
    g.abre();
    assert.deepEqual([g.app.lista(), fs.readdirSync(g.dir)], [[], []]);
  });

  it("a chave do Gemini saiu do CorrerIA no meio", async () => {
    const g = build();
    const id = g.grava(sound(3));
    g.max = 0;
    g.app.escrever(id);
    await g.app.fila;
    assert.match(g.app.lista()[0].erro, /CorrerIA 1\.180\.0/);
  });
});

describe("o Gemini pelo CorrerIA", () => {
  async function withHub(options) {
    const share = path.join(tmpDir("memoria-vozes-"), "share");
    const s = await hubWithVoices(share, options);
    hubs.push(s);
    const state = { ligado: true };
    const c = new Correria({ about: { app: "memoria", nome: "MemorIA", assunto: "teste" }, dir: path.join(share, "memoria"), dataDir: share, port: 1, version: "1.0.0", log: nothingVal, enabled: () => state.ligado, url: "http://app.local:1" });
    const usages = [];
    return { s, estado: state, usos: usages, v: viaCorreria(c, { record: (u) => usages.push(u) }) };
  }

  it("manda o som, lê as vozes e conta no Uso da IA", async () => {
    const { s, usos: usages, v } = await withHub();
    s.falas = () => [{ voz: 0, texto: " Oi. " }, { voz: 1, texto: " " }, { texto: "sem voz" }, null];
    assert.deepEqual(await v.escrever(sound(1)), [{ voz: 0, texto: "Oi." }]);
    assert.deepEqual([s.pedidos[0].url, s.pedidos[0].app, s.pedidos[0].vozes, s.pedidos[0].bytes], ["/api/central/transcrever", "memoria", true, BYTES_S]);
    assert.deepEqual([usages[0].kind, usages[0].entity, usages[0].result, usages[0].uso], ["gravada", "correria.gemini", "ok", { entrada: 100, saida: 20, custo_usd: 0.002 }]);
    s.falas = () => "nada";
    await assert.rejects(v.escrever(sound(1)), { code: "formato" });
    s.status = 429;
    s.codigo = "limite";
    await assert.rejects(v.escrever(sound(1)));
    assert.deepEqual(usages.map((u) => u.result === "ok"), [true, false, false]);
  });

  it("só com um CorrerIA que separa as vozes, ligado aqui", async () => {
    const { s, estado: state, v } = await withHub();
    assert.equal(v.segundos(), 390);
    s.liga({ rota: "/api/central/transcrever" });
    assert.equal(v.segundos(), 0, "o CorrerIA de antes");
    s.liga({ rota: "/api/central/transcrever", vozes: 5000 });
    assert.equal(v.segundos(), 900);
    state.ligado = false;
    assert.equal(v.segundos(), 0);
    await assert.rejects(v.escrever(sound(1)), { code: "sem_central" });
    state.ligado = true;
    fs.rmSync(s.arquivo);
    assert.equal(v.segundos(), 0);
  });
});

describe("as janelas dos outros apps", () => {
  it("só de quem aceita o nome, o dia e a hora", () => {
    const share = tmpDir("memoria-jan-");
    const writes = (app, j) => (fs.mkdirSync(path.join(share, app), { recursive: true }), fs.writeFileSync(path.join(share, app, "integracao.json"), JSON.stringify(j)));
    assert.deepEqual(appsDialogs(share), { cronologia: "", resolvia: "" });
    writes("cronologia", { tela: "/hassio/ingress/abc_cronologia", janela_com: ["nome", "data", "hora"] });
    writes("resolvia", { tela: "/hassio/ingress/abc_resolvia" });
    const j = appsDialogs(share);
    assert.equal(j.resolvia, "", "o ResolvIA de antes");
    writes("resolvia", { tela: "javascript:alert(1)", janela_com: ["nome", "data", "hora"] });
    assert.equal(appsDialogs(share).resolvia, "");
    assert.equal(typeof j.cronologia, "string");
  });
});

describe("o servidor", () => {
  it("grava, escreve a folha no bloco, avisa só quem gravou e marca a linha que foi para a agenda", async () => {
    const dir = tmpDir("memoria-serv-");
    const s = await hubWithVoices(path.join(dir, "share"));
    hubs.push(s);
    const c = await enable(home(Date.now()), { dir, env: { MEMORIA_NB_OLHAR_MS: "60", MEMORIA_GRAVAR_ESPERA: "0" } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const { livre: free, ...rest } = (await ana("bootstrap")).gravar;
    assert.ok(free > 0, "o espaço livre, em MB, para escolher quantas horas gravar");
    assert.deepEqual(rest, { kind: "gravacoes", da: false, aviso: "", gravacoes: [], janelas: { cronologia: "", resolvia: "" } });
    await assert.rejects(ana("gravar/comecar", { block_id: "ideias00001" }), /Ligue Gravar conversa/);
    await ana("settings/save", { app: { correria: true, gravar_on: true } });
    await until(() => (ana.avisos.filter((x) => x.kind === "gravacoes").at(-1) || {}).da === true);
    await assert.rejects(ana("gravar/comecar", { block_id: "nenhum" }), /não existe mais/);
    const { id } = await ana("gravar/comecar", { block_id: "ideias00001" });
    const send = (q, body, user = "u-ana") => fetch(`${c.url}/api/gravar?${q}`, { method: "POST", headers: { "x-remote-user-id": user, "content-type": "application/octet-stream" }, body: body });
    assert.deepEqual(await (await send(`id=${id}&pos=0`, sound(2))).json(), { tem: 2 * BYTES_S });
    assert.equal((await send(`id=${id}&pos=0`, sound(1), "u-beto")).status, 410, "a gravação da Ana não existe para o Beto");
    const missing = await send(`id=${id}&pos=${9 * BYTES_S}`, sound(1));
    assert.deepEqual([missing.status, (await missing.json()).tem], [409, 2 * BYTES_S]);
    assert.equal((await send(`id=${id}&pos=1`, sound(1))).status, 400);
    await assert.rejects(beto("gravar/escrever", { gravacao: id }), { code: "gone" });
    await ana("gravar/escrever", { gravacao: id });
    const ready = await until(() => ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes.find((g) => g.estado === "pronta" || g.estado === "falhou"));
    assert.equal(ready.erro, undefined);
    assert.equal(ready.nome, "Consulta da Ana com a pediatra");
    assert.ok(beto.avisos.filter((x) => x.kind === "gravacoes").every((x) => !x.gravacoes.length));
    const sheet = (await ana("bootstrap")).data.pages.find((p) => p.id === ready.page);
    assert.equal(sheet.block, "ideias00001");
    assert.match(sheet.text, /\*\*Médica:\*\* Bom dia, Ana\.\n\*\*Ana:\*\* Bom dia, doutora\.$/);
    const [row] = makeFromSheet(sheet.text);
    assert.deepEqual([row.nome, row.data, row.hora], ["Voltar na consulta", "2027-01-08", "15:30"]);
    await ana("page/check", { page_id: sheet.id, n: row.n, text: row.linha, foi: "evento" });
    assert.equal(makeFromSheet((await ana("bootstrap")).data.pages.find((p) => p.id === sheet.id).text)[0].foi, "na agenda");
    const usage = kept(dir, "uso_ia");
    assert.match(JSON.stringify(usage), /"gravada"[^]*"resumo"|"resumo"[^]*"gravada"/);
    await ana("gravar/apagar", { gravacao: id });
    assert.deepEqual((await ana("bootstrap")).gravar.gravacoes, []);
    assert.deepEqual(fs.readdirSync(path.join(dir, "gravacoes")), []);
  });

  it("o bloco apagado no meio da escrita: diz, e voltando o bloco dá para tentar de novo", async () => {
    const dir = tmpDir("memoria-serv-");
    const s = await hubWithVoices(path.join(dir, "share"));
    hubs.push(s);
    const data = home(Date.now());
    data.app = { correria: true, gravar_on: true };
    const c = await enable(data, { dir, env: { MEMORIA_GRAVAR_ESPERA: "0" } });
    const ana = await c.tela("u-ana");
    const { id } = await ana("gravar/comecar", { block_id: "ideias00001" });
    await fetch(`${c.url}/api/gravar?id=${id}&pos=0`, { method: "POST", headers: { "x-remote-user-id": "u-ana" }, body: sound(2) });
    let release;
    s.espera = new Promise((ok) => (release = ok));
    await ana("gravar/escrever", { gravacao: id });
    await until(() => s.pedidos.length);
    await ana("block/delete", { block_id: "ideias00001" });
    release();
    const failed = await until(() => (ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes || []).find((g) => g.estado === "falhou"));
    assert.match(failed.erro, /bloco desta gravação foi apagado/);
    await ana("settings/save", { app: { ai_off: true } });
    await ana("gravar/escrever", { gravacao: id });
    const noAi = await until(() => ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes.find((g) => g.estado === "falhou" && !/bloco/.test(g.erro)));
    assert.ok(noAi.erro);
    await assert.rejects(ana("gravar/comecar", { block_id: "mercado0001" }), /Ligue Gravar conversa/, "com o Usar IA desligado");
  });
});

describe("a opção e quem ouve", () => {
  it("Gravar conversa começa desligado e fica guardado", () => {
    const st = new Store(tmpDir("memoria-op-"), nothingVal);
    assert.equal(st.data.app.gravar_on, undefined);
    assert.equal(st.saveSettings({ app: { gravar_on: true } }).app.gravar_on, true);
    assert.equal(st.saveSettings({ app: { gravar_on: null } }).app.gravar_on, undefined);
  });
  it("o aviso leva a cada login só as dele, também sem nenhum bloco escondido", () => {
    const e = { kind: "gravacoes", da: true, gravacoes: [{ id: "1", uid: "u-ana" }, { id: "2", uid: "u-beto" }] };
    assert.deepEqual(noticeFor(e, { blocks: [], pages: [] }, "u-beto").gravacoes.map((g) => g.id), ["2"]);
    assert.deepEqual(noticeFor(e, { blocks: [], pages: [] }, "").gravacoes, []);
  });
});
