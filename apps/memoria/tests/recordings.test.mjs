// MemorIA: o som que chega aos poucos, as partes cortadas no silêncio, o Gemini do CorrerIA que separa as vozes, a folha com o resumo, o que fazer e
// quem falou o quê, e o som que sai do disco no fim.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { guardado, tmpDir } from "./_helpers.mjs";
import { centralComVozes } from "./_central.mjs";
import { ate, fechar, ligar } from "./_server.mjs";
import { casa } from "./fixtures/home.mjs";
import { AI, lerGravada } from "../rootfs/app/ai/ai.js";
import { Correria } from "../rootfs/app/shared/correria.js";
import { diaCerto, fazerDaFolha, linhaDeFazer, linhaFoi, montarFolha } from "../rootfs/app/ai/conversation-page.js";
import { BYTES_S, Gravacoes, MAX_SEGUNDOS, NADA_OUVIDO, comNomes, ondeCortar, paraIa, peloCorreria } from "../rootfs/app/data/recordings.js";
import { janelasDosApps } from "../rootfs/app/integrations/app-windows.js";
import { avisoPara } from "../rootfs/app/services/private.js";
import { Store } from "../rootfs/app/data/store.js";

const centrais = [];
after(async () => {
  for (const c of centrais) await c.close();
  await fechar();
});
const nada = { info() {}, warn() {}, error() {} };

/** Som de `s` segundos: um tom, com silêncio nos trechos [de, ate]. */
function som(s, silencios = []) {
  const b = Buffer.alloc(Math.round(s * 16000) * 2);
  for (let i = 0; i < b.length / 2; i++) {
    const t = i / 16000;
    if (!silencios.some(([a, z]) => t >= a && t < z)) b.writeInt16LE(Math.round(Math.sin(i / 7) * 9000), i * 2);
  }
  return b;
}

const RESPOSTA = { titulo: "Consulta da Ana", resumo: "- Garganta inflamada.", nomes: { "1|0": "Médica", "1|1": "Ana", "2|0": "Médica" }, fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }] };

/** As gravações com vozes e IA inventadas. */
function montar(muda = {}) {
  const g = { dir: path.join(tmpDir("memoria-grav-"), "gravacoes"), partes: [], lidos: [], folhas: [], mudou: 0, t: 1_800_000_000_000, max: 10, falha: null };
  g.abre = () =>
    (g.app = new Gravacoes({
      dir: g.dir, log: nada, livre: () => 1e12, esperas: [0], agora: () => g.t, mudou: () => g.mudou++,
      vozes: { segundos: () => g.max, escrever: async (pcm) => { g.partes.push(pcm.length / BYTES_S); if (g.falha) throw g.falha(g.partes.length); return [{ voz: 0, texto: `Parte ${g.partes.length}.` }, { voz: 1, texto: "Certo." }]; } },
      resumir: async (texto) => { g.lidos.push(texto); if (g.falhaResumo) throw g.falhaResumo; return RESPOSTA; },
      criar: (bloco, textos, quem) => { g.folhas.push({ bloco, textos, quem }); return `folha${g.folhas.length}`; },
      ...muda,
    }));
  g.abre();
  g.ficha = (id) => JSON.parse(fs.readFileSync(path.join(g.dir, `${id}.json`), "utf8"));
  g.temSom = (id) => fs.existsSync(path.join(g.dir, `${id}.pcm`));
  g.grava = (b) => { const { id } = g.app.comecar({ bloco: "b1", uid: "u-ana", quem: "Ana" }); if (b) g.app.som(id, 0, b); return id; };
  return g;
}
const erro = (code, message = "O Google não respondeu.") => Object.assign(new Error(message), { code });

describe("a folha de uma conversa", () => {
  const FOLHA = montarFolha({ titulo: "Consulta da Ana", resumo: "- Garganta inflamada.", fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }, { texto: "Tomar o xarope", data: "", hora: "" }, { texto: "Marcar o exame", data: "2027-01-04", hora: "" }], falas: [{ nome: "Médica", texto: "Bom dia." }, { nome: "Ana", texto: "Oi." }] });

  it("sai com o resumo, o que fazer e quem falou o quê, e as linhas voltam a ser lidas", () => {
    assert.equal(FOLHA, "Consulta da Ana\n\n**Resumo**\n- Garganta inflamada.\n\n**O que fazer**\n☐ Voltar na consulta: 08/01/2027 às 15:30\n☐ Tomar o xarope\n☐ Marcar o exame: 04/01/2027\n\n**Quem falou o quê**\n**Médica:** Bom dia.\n**Ana:** Oi.");
    assert.deepEqual(fazerDaFolha(FOLHA), [
      { n: 6, linha: "Voltar na consulta: 08/01/2027 às 15:30", nome: "Voltar na consulta", data: "2027-01-08", hora: "15:30", feito: false, foi: "" },
      { n: 7, linha: "Tomar o xarope", nome: "Tomar o xarope", data: "", hora: "", feito: false, foi: "" },
      { n: 8, linha: "Marcar o exame: 04/01/2027", nome: "Marcar o exame", data: "2027-01-04", hora: "", feito: false, foi: "" },
    ]);
  });

  it("sem nada a fazer, sem a seção; uma folha qualquer não tem linhas", () => {
    assert.equal(montarFolha({ titulo: "Aula", resumo: "- Verbos." }), "Aula\n\n**Resumo**\n- Verbos.");
    for (const t of ["", null, "Lista\n☐ Leite", "O que fazer\n\n☐ longe do título"]) assert.deepEqual(fazerDaFolha(t), []);
    assert.equal(fazerDaFolha("o que fazer\n☑ Ligar\n☐ Pagar: 31/02/2027 às 10:00").map((x) => `${x.nome}|${x.data}|${x.hora}|${x.feito}`).join(";"), "Ligar|||true;Pagar|||false", "escrita à mão vale; um dia que não existe, não");
  });

  it("a linha que foi para outro app fica marcada e diz para onde", () => {
    const t = linhaFoi(FOLHA, 6, "Voltar na consulta: 08/01/2027 às 15:30", "evento");
    assert.match(t, /^☑ Voltar na consulta: 08\/01\/2027 às 15:30 \(na agenda\)$/m);
    assert.deepEqual(fazerDaFolha(t)[0], { n: 6, linha: "Voltar na consulta: 08/01/2027 às 15:30 (na agenda)", nome: "Voltar na consulta", data: "2027-01-08", hora: "15:30", feito: true, foi: "na agenda" });
    assert.match(linhaFoi(`Nova linha\n${FOLHA}`, 7, "Tomar o xarope", "remedio"), /^☑ Tomar o xarope \(nos remédios\)$/m, "uma linha nova em cima não atrapalha");
    assert.equal(linhaFoi(FOLHA, 6, "Outra coisa", "item"), null, "mudou em outro aparelho");
  });

  it("dias e horas conferidos", () => {
    assert.equal(diaCerto("2027-02-29"), false);
    assert.equal(diaCerto("2028-02-29"), true);
    assert.equal(linhaDeFazer({ texto: "Ligar", hora: "10:00" }), "Ligar", "hora sem dia não diz nada");
  });
});

describe("o que a IA diz da conversa", () => {
  it("conferido: os nomes das vozes, os dias, os tópicos", () => {
    const r = lerGravada({
      titulo: " **Consulta**  da Ana ", resumo: "* Um.\n\n2) Dois.\r\n- Três.",
      vozes: ["1 | 0 | Médica:", "Parte 2 | Voz 1 | Ana", "lixo", 7], fazer: "- Voltar | 2027-01-08 | 15:30\nPagar | amanhã | 10:00\n| 2027-01-01 |\n1. Levar o exame | 2027-01-05 | cedo",
    });
    assert.deepEqual(r, {
      titulo: "Consulta da Ana", resumo: "- Um.\n- Dois.\n- Três.", nomes: { "1|0": "Médica", "2|1": "Ana" },
      fazer: [{ texto: "Voltar", data: "2027-01-08", hora: "15:30" }, { texto: "Pagar", data: "", hora: "" }, { texto: "Levar o exame", data: "2027-01-05", hora: "" }],
    });
    for (const d of [null, {}, { titulo: "x" }, { resumo: "x" }]) assert.throws(() => lerGravada(d), { code: "formato" });
    assert.deepEqual(lerGravada({ titulo: "a", resumo: "b" }).fazer, []);
  });

  it("sem o Home Assistant, diz", async () => {
    await assert.rejects(new AI({ ha: { ready: false }, log: nada }).gravada("x", new Date()), { code: "no_ai" });
  });

  it("as falas seguidas da mesma pessoa ficam juntas; a voz sem nome é Pessoa", () => {
    const partes = [[{ voz: 0, texto: "Oi." }, { voz: 1, texto: "Olá." }], [{ voz: 0, texto: "Então." }, { voz: 0, texto: "Tchau." }, { voz: 2, texto: "Até." }]];
    assert.deepEqual(comNomes(partes, { "1|0": "Médica", "1|1": "Ana", "2|0": "Ana" }), [{ nome: "Médica", texto: "Oi." }, { nome: "Ana", texto: "Olá. Então. Tchau." }, { nome: "Pessoa 1", texto: "Até." }]);
    assert.deepEqual(comNomes(partes).map((f) => f.nome), ["Pessoa 1", "Pessoa 2", "Pessoa 3", "Pessoa 4"], "a Voz 0 de outra parte pode ser outra pessoa");
    assert.equal(paraIa(partes), "[Parte 1]\nVoz 0: Oi.\nVoz 1: Olá.\n\n[Parte 2]\nVoz 0: Então.\nVoz 0: Tchau.\nVoz 2: Até.");
  });
});

describe("as gravações", () => {
  it("o corte cai no silêncio perto do fim da parte", () => {
    assert.equal(ondeCortar(som(5), 10 * BYTES_S), 5 * BYTES_S, "cabe inteira");
    const corte = ondeCortar(som(14, [[7, 7.8]]), 10 * BYTES_S) / BYTES_S;
    assert.ok(corte > 7 && corte < 7.8, `no silêncio (${corte})`);
    assert.equal(ondeCortar(som(14, [[7, 7.8]]), 10 * BYTES_S) % 2, 0);
  });

  it("do começo ao fim: as partes, a folha e o som apagado", async () => {
    const g = montar();
    const id = g.grava(som(14, [[7, 7.8]]));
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
    assert.equal("falas" in g.ficha(id), false, "nem o que foi dito fica na ficha");
    g.t += 47 * 3600000;
    g.app.olhar();
    assert.equal(g.app.lista().length, 1);
    g.t += 2 * 3600000;
    g.app.olhar();
    assert.deepEqual([g.app.lista(), fs.readdirSync(g.dir)], [[], []], "a que ninguém abriu em 2 dias sai do Agora");
  });

  it("os pedaços: repetido fica por cima, faltando diz quanto tem, sem passar de 2 horas", () => {
    const g = montar();
    const id = g.grava(som(2));
    assert.deepEqual(g.app.som(id, 2 * BYTES_S, som(1)), { tem: 3 * BYTES_S });
    assert.deepEqual(g.app.som(id, 2 * BYTES_S, som(1)), { tem: 3 * BYTES_S }, "a resposta que se perdeu");
    assert.throws(() => g.app.som(id, 5 * BYTES_S, som(1)), (e) => e.code === "falta" && e.tem === 3 * BYTES_S);
    for (const pos of [-2, 1, NaN]) assert.throws(() => g.app.som(id, pos, som(1)), { code: "invalid_format" });
    assert.throws(() => g.app.som(id, 0, Buffer.alloc(3)), { code: "invalid_format" });
    fs.truncateSync(path.join(g.dir, `${id}.pcm`), (MAX_SEGUNDOS + 60) * BYTES_S);
    assert.throws(() => g.app.som(id, (MAX_SEGUNDOS + 60) * BYTES_S, som(1)), { code: "too_big" });
    assert.throws(() => g.app.som("outra", 0, som(1)), { code: "gone" });
  });

  it("sem som há 1 minuto: parou; o celular que volta continua a mesma; e dá para escrever a que parou", async () => {
    const g = montar();
    const id = g.grava(som(3));
    g.t += 40000;
    g.app.olhar();
    assert.equal(g.app.lista()[0].estado, "gravando");
    g.t += 40000;
    g.app.olhar();
    assert.equal(g.ficha(id).estado, "parada");
    g.app.som(id, 3 * BYTES_S, som(1));
    assert.equal(g.app.lista()[0].estado, "gravando");
    g.app.som(id, 4 * BYTES_S, som(59));
    assert.equal(g.ficha(id).segundos, 63, "a ficha no disco a cada minuto");
    g.abre();
    assert.equal(g.app.lista()[0].estado, "parada", "o app reiniciou no meio");
    g.max = 390;
    g.app.escrever(id);
    await g.app.fila;
    assert.equal(g.app.lista()[0].estado, "pronta");
    assert.throws(() => g.app.som(id, 0, som(1)), { code: "gone" }, "já terminou");
  });

  it("a falha de passagem tenta de novo; a outra diz o porquê, e o Tentar de novo não paga a parte já escrita", async () => {
    const g = montar();
    g.falha = (n) => (n === 2 ? erro("central_fora") : n >= 3 && g.quebrado ? erro("limite", "Os pedidos de hoje acabaram.") : null);
    g.app.vozes.escrever = async (pcm) => { g.partes.push(pcm.length); const e = g.falha(g.partes.length); if (e) throw e; return [{ voz: 0, texto: `Parte ${g.partes.length}.` }]; };
    g.quebrado = true;
    const id = g.grava(som(14, [[7, 7.8]]));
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
    const g = montar();
    g.falhaResumo = erro("ai_failed", "A IA não respondeu.");
    const id = g.grava(som(3));
    g.app.escrever(id);
    await g.app.fila;
    assert.deepEqual([g.app.lista()[0].erro, g.temSom(id), g.ficha(id).falas.length], ["A IA não respondeu.", false, 1]);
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
    const g = montar();
    const id = g.grava(som(14, [[7, 7.8]]));
    let solta;
    g.app.vozes.escrever = (pcm) => (g.partes.push(pcm.length), g.partes.length === 1 ? [{ voz: 0, texto: "Primeira." }] : new Promise((ok) => (solta = ok)));
    g.app.escrever(id);
    await ate(() => g.partes.length === 2);
    assert.deepEqual([g.app.lista()[0].parte, g.app.lista()[0].partes], [1, 2]);
    const velho = g.app;
    g.abre();
    velho.itens = []; // o app de antes acabou
    solta([]);
    await velho.fila;
    g.app.retomar();
    g.app.retomar();
    await g.app.fila;
    assert.equal(g.partes.length, 3);
    assert.match(g.folhas[0].textos[0], /Primeira\. *[^]*Parte 3\./);
    assert.equal(g.folhas.length, 1);
  });

  it("apagada no meio: nada nasce; sem fala: diz; som curto: diz; apagar de novo não quebra", async () => {
    const g = montar();
    const id = g.grava(som(3));
    let solta;
    g.app.vozes.escrever = () => new Promise((ok) => (solta = ok));
    g.app.escrever(id);
    await ate(() => solta);
    g.app.apagar(id);
    g.app.apagar(id);
    solta([{ voz: 0, texto: "Oi." }]);
    await g.app.fila;
    assert.deepEqual([g.folhas, fs.readdirSync(g.dir)], [[], []]);
    g.app.vozes.escrever = async () => [];
    const muda = g.grava(som(3));
    g.app.escrever(muda);
    await g.app.fila;
    assert.equal(g.app.lista()[0].erro, NADA_OUVIDO);
    assert.throws(() => g.app.escrever(g.grava(som(1))), /Não ouvi nada/);
  });

  it("sem o CorrerIA que separa as vozes, ou sem espaço, não começa", () => {
    const g = montar();
    g.max = 0;
    assert.throws(() => g.app.comecar({ bloco: "b1" }), { code: "sem_central" });
    g.max = 390;
    g.app.livre = () => 100 * 1024 * 1024;
    assert.throws(() => g.app.comecar({ bloco: "b1" }), { code: "sem_espaco" });
    const real = new Gravacoes({ dir: g.dir, log: nada, vozes: { segundos: () => 1 } });
    assert.ok(real.livre() > 0, "o espaço do disco de verdade");
  });

  it("ao abrir: a ficha estragada e o som sem ficha não derrubam nem ficam", () => {
    const g = montar();
    fs.writeFileSync(path.join(g.dir, "abcdefabcdef.json"), "{cortada");
    fs.writeFileSync(path.join(g.dir, "0123456789ab.pcm"), "x");
    g.abre();
    assert.deepEqual([g.app.lista(), fs.readdirSync(g.dir)], [[], []]);
  });

  it("a chave do Gemini saiu do CorrerIA no meio", async () => {
    const g = montar();
    const id = g.grava(som(3));
    g.max = 0;
    g.app.escrever(id);
    await g.app.fila;
    assert.match(g.app.lista()[0].erro, /CorrerIA 1\.180\.0/);
  });
});

describe("o Gemini pelo CorrerIA", () => {
  async function comCentral(opcoes) {
    const share = path.join(tmpDir("memoria-vozes-"), "share");
    const s = await centralComVozes(share, opcoes);
    centrais.push(s);
    const estado = { ligado: true };
    const c = new Correria({ about: { app: "memoria", nome: "MemorIA", assunto: "teste" }, dir: path.join(share, "memoria"), dataDir: share, port: 1, version: "1.0.0", log: nada, enabled: () => estado.ligado, url: "http://app.local:1" });
    const usos = [];
    return { s, estado, usos, v: peloCorreria(c, { record: (u) => usos.push(u) }) };
  }

  it("manda o som, lê as vozes e conta no Uso da IA", async () => {
    const { s, usos, v } = await comCentral();
    s.falas = () => [{ voz: 0, texto: " Oi. " }, { voz: 1, texto: " " }, { texto: "sem voz" }, null];
    assert.deepEqual(await v.escrever(som(1)), [{ voz: 0, texto: "Oi." }]);
    assert.deepEqual([s.pedidos[0].url, s.pedidos[0].app, s.pedidos[0].vozes, s.pedidos[0].bytes], ["/api/central/transcrever", "memoria", true, BYTES_S]);
    assert.deepEqual([usos[0].kind, usos[0].entity, usos[0].result, usos[0].uso], ["gravada", "correria.gemini", "ok", { entrada: 100, saida: 20, custo_usd: 0.002 }]);
    s.falas = () => "nada";
    await assert.rejects(v.escrever(som(1)), { code: "formato" });
    s.status = 429;
    s.codigo = "limite";
    await assert.rejects(v.escrever(som(1)));
    assert.deepEqual(usos.map((u) => u.result === "ok"), [true, false, false]);
  });

  it("só com um CorrerIA que separa as vozes, ligado aqui", async () => {
    const { s, estado, v } = await comCentral();
    assert.equal(v.segundos(), 390);
    s.liga({ rota: "/api/central/transcrever" });
    assert.equal(v.segundos(), 0, "o CorrerIA de antes");
    s.liga({ rota: "/api/central/transcrever", vozes: 5000 });
    assert.equal(v.segundos(), 900);
    estado.ligado = false;
    assert.equal(v.segundos(), 0);
    await assert.rejects(v.escrever(som(1)), { code: "sem_central" });
    estado.ligado = true;
    fs.rmSync(s.arquivo);
    assert.equal(v.segundos(), 0);
  });
});

describe("as janelas dos outros apps", () => {
  it("só de quem aceita o nome, o dia e a hora", () => {
    const share = tmpDir("memoria-jan-");
    const grava = (app, j) => (fs.mkdirSync(path.join(share, app), { recursive: true }), fs.writeFileSync(path.join(share, app, "integracao.json"), JSON.stringify(j)));
    assert.deepEqual(janelasDosApps(share), { cronologia: "", resolvia: "" });
    grava("cronologia", { tela: "/hassio/ingress/abc_cronologia", janela_com: ["nome", "data", "hora"] });
    grava("resolvia", { tela: "/hassio/ingress/abc_resolvia" });
    const j = janelasDosApps(share);
    assert.equal(j.resolvia, "", "o ResolvIA de antes");
    grava("resolvia", { tela: "javascript:alert(1)", janela_com: ["nome", "data", "hora"] });
    assert.equal(janelasDosApps(share).resolvia, "");
    assert.equal(typeof j.cronologia, "string");
  });
});

describe("o servidor", () => {
  it("grava, escreve a folha no bloco, avisa só quem gravou e marca a linha que foi para a agenda", async () => {
    const dir = tmpDir("memoria-serv-");
    const s = await centralComVozes(path.join(dir, "share"));
    centrais.push(s);
    const c = await ligar(casa(Date.now()), { dir, env: { MEMORIA_NB_OLHAR_MS: "60", MEMORIA_GRAVAR_ESPERA: "0" } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    assert.deepEqual((await ana("bootstrap")).gravar, { kind: "gravacoes", da: false, aviso: "", gravacoes: [], janelas: { cronologia: "", resolvia: "" } });
    await assert.rejects(ana("gravar/comecar", { block_id: "ideias00001" }), /Ligue Gravar conversa/);
    await ana("settings/save", { app: { correria: true, gravar_on: true } });
    await ate(() => (ana.avisos.filter((x) => x.kind === "gravacoes").at(-1) || {}).da === true);
    await assert.rejects(ana("gravar/comecar", { block_id: "nenhum" }), /não existe mais/);
    const { id } = await ana("gravar/comecar", { block_id: "ideias00001" });
    const manda = (q, corpo, usuario = "u-ana") => fetch(`${c.url}/api/gravar?${q}`, { method: "POST", headers: { "x-remote-user-id": usuario, "content-type": "application/octet-stream" }, body: corpo });
    assert.deepEqual(await (await manda(`id=${id}&pos=0`, som(2))).json(), { tem: 2 * BYTES_S });
    assert.equal((await manda(`id=${id}&pos=0`, som(1), "u-beto")).status, 410, "a gravação da Ana não existe para o Beto");
    const falta = await manda(`id=${id}&pos=${9 * BYTES_S}`, som(1));
    assert.deepEqual([falta.status, (await falta.json()).tem], [409, 2 * BYTES_S]);
    assert.equal((await manda(`id=${id}&pos=1`, som(1))).status, 400);
    await assert.rejects(beto("gravar/escrever", { gravacao: id }), { code: "gone" });
    await ana("gravar/escrever", { gravacao: id });
    const pronta = await ate(() => ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes.find((g) => g.estado === "pronta" || g.estado === "falhou"));
    assert.equal(pronta.erro, undefined);
    assert.equal(pronta.nome, "Consulta da Ana com a pediatra");
    assert.ok(beto.avisos.filter((x) => x.kind === "gravacoes").every((x) => !x.gravacoes.length));
    const folha = (await ana("bootstrap")).data.pages.find((p) => p.id === pronta.page);
    assert.equal(folha.block, "ideias00001");
    assert.match(folha.text, /\*\*Médica:\*\* Bom dia, Ana\.\n\*\*Ana:\*\* Bom dia, doutora\.$/);
    const [linha] = fazerDaFolha(folha.text);
    assert.deepEqual([linha.nome, linha.data, linha.hora], ["Voltar na consulta", "2027-01-08", "15:30"]);
    await ana("page/check", { page_id: folha.id, n: linha.n, text: linha.linha, foi: "evento" });
    assert.equal(fazerDaFolha((await ana("bootstrap")).data.pages.find((p) => p.id === folha.id).text)[0].foi, "na agenda");
    const uso = guardado(dir, "uso_ia");
    assert.match(JSON.stringify(uso), /"gravada"[^]*"resumo"|"resumo"[^]*"gravada"/);
    await ana("gravar/apagar", { gravacao: id });
    assert.deepEqual((await ana("bootstrap")).gravar.gravacoes, []);
    assert.deepEqual(fs.readdirSync(path.join(dir, "gravacoes")), []);
  });

  it("o bloco apagado no meio da escrita: diz, e voltando o bloco dá para tentar de novo", async () => {
    const dir = tmpDir("memoria-serv-");
    const s = await centralComVozes(path.join(dir, "share"));
    centrais.push(s);
    const dados = casa(Date.now());
    dados.app = { correria: true, gravar_on: true };
    const c = await ligar(dados, { dir, env: { MEMORIA_GRAVAR_ESPERA: "0" } });
    const ana = await c.tela("u-ana");
    const { id } = await ana("gravar/comecar", { block_id: "ideias00001" });
    await fetch(`${c.url}/api/gravar?id=${id}&pos=0`, { method: "POST", headers: { "x-remote-user-id": "u-ana" }, body: som(2) });
    let solta;
    s.espera = new Promise((ok) => (solta = ok));
    await ana("gravar/escrever", { gravacao: id });
    await ate(() => s.pedidos.length);
    await ana("block/delete", { block_id: "ideias00001" });
    solta();
    const falhou = await ate(() => (ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes || []).find((g) => g.estado === "falhou"));
    assert.match(falhou.erro, /bloco desta gravação foi apagado/);
    await ana("settings/save", { app: { ai_off: true } });
    await ana("gravar/escrever", { gravacao: id });
    const semIa = await ate(() => ana.avisos.filter((x) => x.kind === "gravacoes").at(-1).gravacoes.find((g) => g.estado === "falhou" && !/bloco/.test(g.erro)));
    assert.ok(semIa.erro);
    await assert.rejects(ana("gravar/comecar", { block_id: "mercado0001" }), /Ligue Gravar conversa/, "com o Usar IA desligado");
  });
});

describe("a opção e quem ouve", () => {
  it("Gravar conversa começa desligado e fica guardado", () => {
    const st = new Store(tmpDir("memoria-op-"), nada);
    assert.equal(st.data.app.gravar_on, undefined);
    assert.equal(st.saveSettings({ app: { gravar_on: true } }).app.gravar_on, true);
    assert.equal(st.saveSettings({ app: { gravar_on: null } }).app.gravar_on, undefined);
  });
  it("o aviso leva a cada login só as dele, também sem nenhum bloco escondido", () => {
    const e = { kind: "gravacoes", da: true, gravacoes: [{ id: "1", uid: "u-ana" }, { id: "2", uid: "u-beto" }] };
    assert.deepEqual(avisoPara(e, { blocks: [], pages: [] }, "u-beto").gravacoes.map((g) => g.id), ["2"]);
    assert.deepEqual(avisoPara(e, { blocks: [], pages: [] }, "").gravacoes, []);
  });
});
