// O Procurar acha o que está na foto. A IA escreve o que há em cada foto nova das folhas (ai/look-at-photos.js), o texto fica na folha (page.fotos), e a
// busca da tela e a do CorrerIA olham isso. Uma casa inventada (Ana e Beto), fotos de mentira e a IA do dev/fake-ha.mjs.
import "./_lit.mjs";
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { AI, SO_MATERIAL } from "../rootfs/app/ai/ai.js";
import { callTool, listTools, recursosDe } from "../rootfs/app/ai/tools.js";
import { Fotos } from "../rootfs/app/data/photos.js";
import { ditoDasFotos, ditosDe, marcaDaFoto, MAX_DITO } from "../rootfs/app/helpers/links.js";
import { ESPERA_MS, Olhar } from "../rootfs/app/ai/look-at-photos.js";
import { deFora } from "../rootfs/app/services/private.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { fakeLog, guarda, tmpDir } from "./_helpers.mjs";
import { ate, fechar, ligar } from "./_server.mjs";

const { procura, trechoDe } = await import("../frontend/src/screens/pages.js");
after(fechar);
const LUZ = "Quadro de luz com os nomes dos disjuntores. Escrito: Chuveiro, Cozinha, Sala";
const n = (x) => [x >> 8, x & 255];
/** Um JPEG de mentira: só o cabeçalho, com o tamanho, e uns bytes. */
const jpeg = (extra = "") => Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 4, 1, 2, 0xff, 0xc0, 0, 17, 8, ...n(600), ...n(800), 3]), Buffer.alloc(9), Buffer.from(extra)]);

/** A casa: o bloco da Casa, o de todos, e o Só eu vejo da Ana; e a IA de mentira, que conta o que leu. */
function casa({ app = { fotos_ia: 1 }, ler } = {}) {
  const dir = tmpDir("memoria-olhar-");
  const log = fakeLog();
  const blocks = [{ id: "casa000001", name: "Casa", color: "azul", order: 1, created: 1 }, { id: "segredo001", name: "Segredo", color: "lilas", order: 2, created: 1, so: "u-ana" }];
  fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify({ blocks, pages: [], app }));
  const store = new Store(dir, log);
  const fotos = new Fotos(path.join(dir, "fotos"), log);
  const lidas = [];
  const mudou = [];
  const olhar = new Olhar({
    store: deFora(store), fotos, log,
    chave: () => (store.data.app.fotos_ia ? { desde: store.data.app.fotos_ia, ate: store.data.app.fotos_ate } : null),
    ler: async (d) => (lidas.push(d.subarray(27).toString()), ler ? ler(d, lidas.length) : LUZ),
    mudou: (p) => mudou.push(p.id),
  });
  const folha = (texto, block = "casa000001") => store.savePage({ block, text: texto });
  return { dir, store, fotos, lidas, mudou, olhar, log, folha };
}
const ditos = (c) => c.store.data.pages.map((p) => p.fotos || null);

describe("a leitura das fotos", () => {
  it("cada foto nova, uma vez, e o texto da folha não muda", async () => {
    const c = casa();
    const [a, b] = [c.fotos.guardar(jpeg("a")), c.fotos.guardar(jpeg("b"))];
    const p = c.folha(`Luz ${marcaDaFoto(a)} ${marcaDaFoto(b)}`);
    const { text, updated } = p;
    await Promise.all([c.olhar.passa(), c.olhar.passa()]);
    assert.deepEqual(c.lidas, ["a", "b"]);
    assert.deepEqual(ditos(c), [{ [a]: LUZ, [b]: LUZ }]);
    assert.deepEqual([p.text, p.updated], [text, updated], "a Editada em é a do texto");
    assert.deepEqual(c.mudou, [p.id, p.id], "as telas abertas recebem");
    await c.olhar.passa();
    assert.equal(c.lidas.length, 2);
    // a mesma foto levada para outra folha aproveita o que já foi escrito
    c.folha(`Cópia ${marcaDaFoto(a)}`);
    await c.olhar.passa();
    assert.deepEqual([c.lidas.length, ditos(c)[1]], [2, { [a]: LUZ }]);
  });

  it("as de um bloco Só eu vejo nunca vão à IA, nem com o Ler as de antes", async () => {
    const c = casa({ app: { fotos_ia: 1, fotos_ate: Date.now() + 1000 } });
    c.folha(marcaDaFoto(c.fotos.guardar(jpeg("segredo"))), "segredo001");
    await c.olhar.passa();
    assert.deepEqual([c.lidas, ditos(c)], [[], [null]]);
  });

  it("desligada, nada; ligada, só as que chegam depois; e o Ler as de antes", async () => {
    const c = casa({ app: {} });
    const velha = c.fotos.guardar(jpeg("velha"));
    c.folha(marcaDaFoto(velha));
    c.folha("[Foto abc1234q]"); // a que não está mais guardada
    await c.olhar.passa();
    assert.deepEqual(c.lidas, []);
    fs.utimesSync(c.fotos.caminho(velha), 1000, 1000);
    const { app } = c.store.saveSettings({ app: { fotos_ia: true } });
    const desde = app.fotos_ia;
    assert.ok(desde > 1.7e12 && !app.fotos_ate, "desde agora");
    await c.olhar.passa();
    assert.deepEqual(c.lidas, []);
    assert.equal(c.store.saveSettings({ app: { fotos_ia: true } }).app.fotos_ia, desde, "ligar de novo não muda desde quando");
    assert.ok(c.store.saveSettings({ app: { fotos_ia: "antes" } }).app.fotos_ate >= desde);
    await c.olhar.passa();
    assert.deepEqual([c.lidas, ditos(c)], [["velha"], [{ [velha]: LUZ }, { abc1234q: "" }]]);
    // a que voltou de um backup é mais nova que a folha dela: não vai sozinha
    const volta = c.fotos.guardar(jpeg("volta"));
    fs.utimesSync(c.fotos.caminho(volta), new Date(Date.now() + 60000), new Date(Date.now() + 60000));
    c.folha(marcaDaFoto(volta));
    await c.olhar.passa();
    assert.equal(c.lidas.length, 1);
    assert.deepEqual(c.store.saveSettings({ app: { fotos_ia: null } }).app, {}, "desligada, nada fica");
  });

  it("a IA que não responde para a passada; a foto que ela não lê três vezes fica sem nada escrito", async () => {
    let erro = Object.assign(new Error("Sem IA"), { code: "no_ai" });
    const c = casa({ ler: () => { if (erro) throw erro; return LUZ; } });
    const [a, b] = [c.fotos.guardar(jpeg("a")), c.fotos.guardar(jpeg("b"))];
    c.folha(`${marcaDaFoto(a)} ${marcaDaFoto(b)}`);
    for (let i = 0; i < 4; i++) await c.olhar.passa();
    erro = new Error("429 quota");
    for (let i = 0; i < 4; i++) await c.olhar.passa();
    assert.deepEqual([c.lidas.length, ditos(c)], [8, [null]], "sem a IA ou no limite, espera quanto for");
    erro = new Error("não abriu");
    await c.olhar.passa();
    await c.olhar.passa();
    assert.deepEqual(ditos(c), [null]);
    c.olhar.ler = async (d) => { c.lidas.push(d.subarray(27).toString()); if (c.lidas.at(-1) === "a") throw erro; return LUZ; };
    await c.olhar.passa();
    assert.deepEqual(ditos(c), [{ [a]: "", [b]: LUZ }]);
    assert.match(c.log.of("warn").at(-1), /a IA não descreveu \(não abriu\)/);
  });

  it("a folha apagada ou que virou Só eu vejo no meio da leitura; e o disco que falha", async () => {
    const c = casa();
    const p = c.folha(marcaDaFoto(c.fotos.guardar(jpeg("a"))));
    c.olhar.ler = async () => (c.store.savePage({ id: p.id, block: "segredo001" }), LUZ);
    await c.olhar.passa();
    assert.deepEqual(ditos(c), [null]);
    c.folha(marcaDaFoto(c.fotos.guardar(jpeg("b"))));
    c.olhar.ler = async () => LUZ;
    c.olhar.mudou = () => { throw new Error("cheio"); };
    await c.olhar.passa();
    assert.match(c.log.of("warn").at(-1), /Fotos das folhas: cheio/);
    assert.equal(c.olhar.indo, false);
  });

  it("espera um pouco depois da última mudança", async () => {
    assert.equal(ESPERA_MS, 20000);
    const c = casa();
    c.folha(marcaDaFoto(c.fotos.guardar(jpeg("a"))));
    c.olhar.logo();
    c.olhar.logo(5);
    await ate(() => c.mudou.length);
    assert.deepEqual(c.lidas, ["a"]);
  });
});

describe("o que há na foto, na folha", () => {
  const [A, B] = ["ab12cd3h", "ab12cd3v"];
  it("só o das fotos que estão nela, limpo", () => {
    assert.deepEqual(ditosDe({ text: `${marcaDaFoto(A)} oi`, fotos: { [A]: "  Um\n quadro ", [B]: "outra" } }), { [A]: "Um quadro" });
    assert.deepEqual([ditosDe(null), ditosDe({ text: marcaDaFoto(A), fotos: { [A]: 3 } }), ditosDe({ text: marcaDaFoto(A), fotos: "x" })], [{}, {}, {}]);
    assert.equal(ditosDe({ text: marcaDaFoto(A), fotos: { [A]: "a".repeat(900) } })[A].length, MAX_DITO);
    assert.equal(ditoDasFotos({ text: `${marcaDaFoto(A)} ${marcaDaFoto(B)}`, fotos: { [A]: "Sol", [B]: "Mar" } }), "Sol · Mar");
    assert.equal(ditoDasFotos({ text: marcaDaFoto(A) }), "");
  });

  it("a pessoa corrige; o texto, a hora e as outras fotos ficam; vai no backup e volta", () => {
    const c = casa();
    const p = c.folha(`Casa ${marcaDaFoto(A)}`);
    const { updated } = p;
    assert.deepEqual(c.store.saveFoto(p.id, A, " Portão novo ").fotos, { [A]: "Portão novo" });
    assert.equal(p.updated, updated);
    assert.throws(() => c.store.saveFoto(p.id, B, "x"), { code: "gone" });
    assert.throws(() => c.store.saveFoto("naoexiste1", A, "x"), { code: "gone" });
    assert.equal(c.store.savePage({ id: p.id, text: `Casa nova ${marcaDaFoto(A)}` }).fotos[A], "Portão novo", "escrever na folha não apaga");
    assert.equal(c.store.savePage({ block: "casa000001", text: marcaDaFoto(A), fotos: { [A]: "Voltou", [B]: "não" } }).fotos[A], "Voltou", "a folha que volta pelo Desfazer");
    assert.deepEqual(normalize(JSON.parse(JSON.stringify(c.store.data))).pages.map((x) => x.fotos), [{ [A]: "Portão novo" }, { [A]: "Voltou" }]);
    // ao abrir, a foto que saiu da folha leva a descrição
    c.store.savePage({ id: p.id, text: "Casa sem foto" });
    guarda(c.dir, "dados", c.store.data);
    assert.deepEqual(new Store(c.dir, c.log).data.pages.map((x) => x.fotos), [{}, { [A]: "Voltou" }]);
  });
});

describe("a busca", () => {
  const A = "ab12cd3h";
  const bloco = { id: "casa000001", name: "Casa" };
  const luz = { id: "p1", block: bloco.id, text: `Eletricista\nLigar na segunda ${marcaDaFoto(A)}`, fotos: { [A]: LUZ }, updated: 2, created: 2, times: [] };
  const banho = { id: "p2", block: bloco.id, text: "Trocar o chuveiro", updated: 1, created: 1, times: [] };

  it("a da tela: acha pela foto e mostra o que há nela", () => {
    const folhas = [luz, banho].map((p) => ({ b: bloco, p }));
    assert.deepEqual(procura(folhas, "chuveiro").map((f) => f.p.id), ["p1", "p2"]);
    assert.deepEqual(procura(folhas, "disjuntores segunda").map((f) => f.p.id), ["p1"], "uma palavra na foto e outra no texto");
    assert.equal(procura(folhas, "geladeira").length, 0);
    assert.equal(trechoDe(luz, "chuveiro"), `Na foto: ${LUZ}`);
    assert.equal(trechoDe(luz, "segunda"), "Ligar na segunda");
    // de várias fotos, a que tem a palavra; numa descrição comprida, o pedaço dela
    const praia = { ...luz, text: `${luz.text} ${marcaDaFoto("ab12cd3v")}`, fotos: { [A]: "Portão novo", ab12cd3v: LUZ } };
    assert.equal(trechoDe({ ...praia }, "chuveiro segunda"), `Na foto: ${LUZ}`);
    assert.equal(trechoDe({ ...praia, fotos: { ab12cd3v: `${"Uma parede branca. ".repeat(6)}${LUZ}` } }, "quadro"), `Na foto: …branca. Uma parede branca. ${LUZ}`);
    assert.equal(trechoDe({ ...luz, text: `Os disjuntores e o quadro ${marcaDaFoto(A)}` }, "nomes dos disjuntores"), `Na foto: ${LUZ}`);
    assert.equal(trechoDe(banho, "chuveiro"), "");
  });

  it("a do CorrerIA: buscar, ler_folha e corrigir pelo editar_folha", () => {
    const c = casa();
    const p = c.folha(luz.text);
    c.store.saveFoto(p.id, A, LUZ);
    const usa = (nome, args) => callTool(nome, args, { store: c.store }).texto;
    const achou = JSON.parse(usa("buscar", { texto: "chuveiro" }));
    assert.deepEqual([achou.encontradas, achou.folhas[0].trecho], [1, `Na foto: ${LUZ}`]);
    assert.equal(JSON.parse(usa("buscar", { texto: "segunda" })).folhas[0].trecho.includes("Na foto"), false);
    assert.deepEqual(JSON.parse(usa("ler_folha", { folha: p.id })).fotos, [{ foto: A, o_que_ha: LUZ }]);
    assert.match(usa("editar_folha", { folha: p.id, foto: `[Foto ${A}]`, o_que_ha: "Portão" }), /^Alterada \(o que há na foto\)/);
    assert.match(usa("editar_folha", { folha: p.id, trocar: "segunda", por: "terça", foto: A, o_que_ha: "Portão novo" }), /^Alterada \(um trecho; o que há na foto\)/);
    assert.deepEqual([p.fotos[A], p.text.includes("terça")], ["Portão novo", true]);
    assert.throws(() => usa("editar_folha", { folha: p.id, foto: A }), /vêm juntos/);
    assert.throws(() => usa("editar_folha", { folha: p.id, o_que_ha: "x" }), /vêm juntos/);
    assert.throws(() => usa("editar_folha", { folha: p.id, foto: "ab12cd3v", o_que_ha: "x" }), /não está na folha/);
    assert.throws(() => usa("editar_folha", { folha: p.id }), /foto e o_que_ha/);
    const sem = c.folha("Só texto");
    assert.equal("fotos" in JSON.parse(usa("ler_folha", { folha: sem.id })), false);
    assert.ok(listTools(recursosDe({})).ferramentas.find((f) => f.nome === "editar_folha").entrada.properties.o_que_ha);
  });

  it("as opções pelo CorrerIA", () => {
    const c = casa({ app: {} });
    const usa = (nome, args) => callTool(nome, args, { store: c.store, aplicar: (x) => c.store.saveSettings(x) }).texto;
    assert.equal(JSON.parse(usa("opcoes", {})).procurar_nas_fotos, false);
    assert.match(usa("mudar_opcoes", { procurar_nas_fotos: true }), /Procurar nas fotos ligado/i);
    assert.equal(JSON.parse(usa("opcoes", {})).procurar_nas_fotos, true);
    assert.match(usa("mudar_opcoes", { procurar_nas_fotos: false }), /Procurar nas fotos desligado/i);
    assert.deepEqual(c.store.data.app, {});
  });
});

describe("a IA", () => {
  const mk = (dados, { ready = true, media = tmpDir("memoria-olhar-ia-") } = {}) => {
    const pedidos = [];
    const send = async (m) => {
      if (m.type === "get_states") return [{ entity_id: "ai_task.olho", state: "unknown", attributes: { friendly_name: "Olho", supported_features: 3 } }];
      if (m.type !== "call_service") return {};
      pedidos.push(m.service_data);
      return { response: { data: dados } };
    };
    return { ai: new AI({ ha: { ready, send, log: fakeLog() }, log: fakeLog(), mediaDir: media, selected: () => "", selectedPhotos: () => "" }), pedidos };
  };

  it("uma foto por pedido, com a guarda, e o que volta numa linha", async () => {
    const { ai, pedidos } = mk({ ha: "Quadro de luz. ", escrito: "Chuveiro,\nCozinha" });
    const r = await ai.olhar(jpeg("x"));
    assert.deepEqual([r.texto, r.provider], ["Quadro de luz. Escrito: Chuveiro, Cozinha", "Olho"]);
    assert.equal(pedidos[0].task_name, "MemorIA: Descrever foto da folha");
    assert.equal(pedidos[0].attachments.length, 1);
    assert.ok(pedidos[0].instructions.startsWith(SO_MATERIAL) && /Nunca copie senha/.test(pedidos[0].instructions));
    assert.equal((await mk({ ha: "Praia" }).ai.olhar(jpeg())).texto, "Praia");
    assert.equal((await mk({ escrito: "Bolo" }).ai.olhar(jpeg())).texto, "Escrito: Bolo");
  });

  it("sem resposta, sem o Home Assistant e sem a pasta de mídia", async () => {
    await assert.rejects(mk({}).ai.olhar(jpeg()), { code: "formato" });
    await assert.rejects(mk(null).ai.olhar(jpeg()), { code: "formato" });
    await assert.rejects(mk({}, { ready: false }).ai.olhar(jpeg()), { code: "no_ai" });
    const { ai } = mk({});
    ai.mediaWritable = () => false;
    await assert.rejects(ai.olhar(jpeg()), { code: "no_media" });
  });
});

describe("no servidor", () => {
  it("a foto posta na folha é descrita sozinha e aparece nas telas; a pessoa corrige; o Só eu vejo continua fechado", async () => {
    const blocks = [{ id: "casa000001", name: "Casa", color: "azul", order: 1, created: 1 }, { id: "segredo001", name: "Segredo", color: "lilas", order: 2, created: 1, so: "u-ana" }];
    const c = await ligar({ blocks, pages: [] }, { env: { MEMORIA_OLHAR_MS: "30" } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    await ana("settings/save", { app: { fotos_ia: true } });
    const manda = async (extra) => (await (await fetch(`${c.url}/api/foto`, { method: "POST", headers: { "content-type": "image/jpeg" }, body: jpeg(extra) })).json()).id;
    const [foto, segredo] = [await manda("a"), await manda("b")];
    const escondida = await ana("page/save", { page: { block: "segredo001", text: marcaDaFoto(segredo) } });
    const p = await ana("page/save", { page: { block: "casa000001", text: `Luz ${marcaDaFoto(foto)}` } });
    const chegou = await ate(() => beto.avisos.find((e) => e.kind === "page" && e.page.id === p.id && (e.page.fotos || {})[foto]));
    assert.ok(chegou.page.fotos[foto].length > 3);
    assert.equal(chegou.quem, undefined, "ninguém escreveu na folha");
    const uso = await ana("usage");
    assert.match(JSON.stringify(uso), /olhar/);
    assert.deepEqual((await beto("page/foto", { page_id: p.id, foto, texto: "Quadro de luz" })).fotos, { [foto]: "Quadro de luz" });
    await assert.rejects(beto("page/foto", { page_id: escondida.id, foto: segredo, texto: "x" }));
    assert.equal((await ana("bootstrap")).data.pages.find((x) => x.id === escondida.id).fotos, undefined);
    assert.equal(beto.avisos.some((e) => e.page && e.page.id === escondida.id), false);
  });
});
