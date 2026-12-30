// O Procurar acha o que está na foto. A IA escreve o que há em cada foto nova das folhas (ai/look-at-photos.js), o texto fica na folha (page.fotos), e a
// busca da tela e a do CorrerIA olham isso. Uma casa inventada (Ana e Beto), fotos de mentira e a IA do dev/fake-ha.mjs.
import "./_lit.mjs";
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { AI, MATERIAL_ONLY } from "../rootfs/app/ai/ai.js";
import { callTool, listTools, featuresOf } from "../rootfs/app/ai/tools.js";
import { Photos } from "../rootfs/app/data/photos.js";
import { saidOfPhotos, spokenOf, photoMark, MAX_SAID } from "../rootfs/app/helpers/links.js";
import { WAIT_MS, PhotoReader } from "../rootfs/app/ai/look-at-photos.js";
import { fromOutside } from "../rootfs/app/services/private.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { fakeLog, stashes, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";

const { search, excerptOf } = await import("../frontend/src/screens/pages.js");
after(close);
const LIGHT = "Quadro de luz com os nomes dos disjuntores. Escrito: Chuveiro, Cozinha, Sala";
const n = (x) => [x >> 8, x & 255];
/** Um JPEG de mentira: só o cabeçalho, com o tamanho, e uns bytes. */
const jpeg = (extra = "") => Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 4, 1, 2, 0xff, 0xc0, 0, 17, 8, ...n(600), ...n(800), 3]), Buffer.alloc(9), Buffer.from(extra)]);

/** A casa: o bloco da Casa, o de todos, e o Só eu vejo da Ana; e a IA de mentira, que conta o que leu. */
function home({ app = { fotos_ia: 1 }, ler: read } = {}) {
  const dir = tmpDir("memoria-olhar-");
  const log = fakeLog();
  const blocks = [{ id: "casa000001", name: "Casa", color: "azul", order: 1, created: 1 }, { id: "segredo001", name: "Segredo", color: "lilas", order: 2, created: 1, so: "u-ana" }];
  fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify({ blocks, pages: [], app }));
  const store = new Store(dir, log);
  const photos = new Photos(path.join(dir, "fotos"), log);
  const readItems = [];
  const changed = [];
  const lookAt = new PhotoReader({
    store: fromOutside(store), fotos: photos, log,
    chave: () => (store.data.app.fotos_ia ? { desde: store.data.app.fotos_ia, ate: store.data.app.fotos_ate } : null),
    ler: async (d) => (readItems.push(d.subarray(27).toString()), read ? read(d, readItems.length) : LIGHT),
    mudou: (p) => changed.push(p.id),
  });
  const sheet = (text, block = "casa000001") => store.savePage({ block, text: text });
  return { dir, store, fotos: photos, lidas: readItems, mudou: changed, olhar: lookAt, log, folha: sheet };
}
const spokenList = (c) => c.store.data.pages.map((p) => p.fotos || null);

describe("a leitura das fotos", () => {
  it("cada foto nova, uma vez, e o texto da folha não muda", async () => {
    const c = home();
    const [a, b] = [c.fotos.guardar(jpeg("a")), c.fotos.guardar(jpeg("b"))];
    const p = c.folha(`Luz ${photoMark(a)} ${photoMark(b)}`);
    const { text, updated } = p;
    await Promise.all([c.olhar.passes(), c.olhar.passes()]);
    assert.deepEqual(c.lidas, ["a", "b"]);
    assert.deepEqual(spokenList(c), [{ [a]: LIGHT, [b]: LIGHT }]);
    assert.deepEqual([p.text, p.updated], [text, updated], "a Editada em é a do texto");
    assert.deepEqual(c.mudou, [p.id, p.id], "as telas abertas recebem");
    await c.olhar.passes();
    assert.equal(c.lidas.length, 2);
    // a mesma foto levada para outra folha aproveita o que já foi escrito
    c.folha(`Cópia ${photoMark(a)}`);
    await c.olhar.passes();
    assert.deepEqual([c.lidas.length, spokenList(c)[1]], [2, { [a]: LIGHT }]);
  });

  it("as de um bloco Só eu vejo nunca vão à IA, nem com o Ler as de antes", async () => {
    const c = home({ app: { fotos_ia: 1, fotos_ate: Date.now() + 1000 } });
    c.folha(photoMark(c.fotos.guardar(jpeg("segredo"))), "segredo001");
    await c.olhar.passes();
    assert.deepEqual([c.lidas, spokenList(c)], [[], [null]]);
  });

  it("desligada, nada; ligada, só as que chegam depois; e o Ler as de antes", async () => {
    const c = home({ app: {} });
    const stale = c.fotos.guardar(jpeg("velha"));
    c.folha(photoMark(stale));
    c.folha("[Foto abc1234q]"); // a que não está mais guardada
    await c.olhar.passes();
    assert.deepEqual(c.lidas, []);
    fs.utimesSync(c.fotos.caminho(stale), 1000, 1000);
    const { app } = c.store.saveSettings({ app: { fotos_ia: true } });
    const since = app.fotos_ia;
    assert.ok(since > 1.7e12 && !app.fotos_ate, "desde agora");
    await c.olhar.passes();
    assert.deepEqual(c.lidas, []);
    assert.equal(c.store.saveSettings({ app: { fotos_ia: true } }).app.fotos_ia, since, "ligar de novo não muda desde quando");
    assert.ok(c.store.saveSettings({ app: { fotos_ia: "antes" } }).app.fotos_ate >= since);
    await c.olhar.passes();
    assert.deepEqual([c.lidas, spokenList(c)], [["velha"], [{ [stale]: LIGHT }, { abc1234q: "" }]]);
    // a que voltou de um backup é mais nova que a folha dela: não vai sozinha
    const back = c.fotos.guardar(jpeg("volta"));
    fs.utimesSync(c.fotos.caminho(back), new Date(Date.now() + 60000), new Date(Date.now() + 60000));
    c.folha(photoMark(back));
    await c.olhar.passes();
    assert.equal(c.lidas.length, 1);
    assert.deepEqual(c.store.saveSettings({ app: { fotos_ia: null } }).app, {}, "desligada, nada fica");
  });

  it("a IA que não responde para a passada; a foto que ela não lê três vezes fica sem nada escrito", async () => {
    let error = Object.assign(new Error("Sem IA"), { code: "no_ai" });
    const c = home({ ler: () => { if (error) throw error; return LIGHT; } });
    const [a, b] = [c.fotos.guardar(jpeg("a")), c.fotos.guardar(jpeg("b"))];
    c.folha(`${photoMark(a)} ${photoMark(b)}`);
    for (let i = 0; i < 4; i++) await c.olhar.passes();
    error = new Error("429 quota");
    for (let i = 0; i < 4; i++) await c.olhar.passes();
    assert.deepEqual([c.lidas.length, spokenList(c)], [8, [null]], "sem a IA ou no limite, espera quanto for");
    error = new Error("não abriu");
    await c.olhar.passes();
    await c.olhar.passes();
    assert.deepEqual(spokenList(c), [null]);
    c.olhar.ler = async (d) => { c.lidas.push(d.subarray(27).toString()); if (c.lidas.at(-1) === "a") throw error; return LIGHT; };
    await c.olhar.passes();
    assert.deepEqual(spokenList(c), [{ [a]: "", [b]: LIGHT }]);
    assert.match(c.log.of("warn").at(-1), /a IA não descreveu \(não abriu\)/);
  });

  it("a folha apagada ou que virou Só eu vejo no meio da leitura; e o disco que falha", async () => {
    const c = home();
    const p = c.folha(photoMark(c.fotos.guardar(jpeg("a"))));
    c.olhar.ler = async () => (c.store.savePage({ id: p.id, block: "segredo001" }), LIGHT);
    await c.olhar.passes();
    assert.deepEqual(spokenList(c), [null]);
    c.folha(photoMark(c.fotos.guardar(jpeg("b"))));
    c.olhar.ler = async () => LIGHT;
    c.olhar.mudou = () => { throw new Error("cheio"); };
    await c.olhar.passes();
    assert.match(c.log.of("warn").at(-1), /Fotos das folhas: cheio/);
    assert.equal(c.olhar.indo, false);
  });

  it("espera um pouco depois da última mudança", async () => {
    assert.equal(WAIT_MS, 20000);
    const c = home();
    c.folha(photoMark(c.fotos.guardar(jpeg("a"))));
    c.olhar.logo();
    c.olhar.logo(5);
    await until(() => c.mudou.length);
    assert.deepEqual(c.lidas, ["a"]);
  });
});

describe("o que há na foto, na folha", () => {
  const [A, B] = ["ab12cd3h", "ab12cd3v"];
  it("só o das fotos que estão nela, limpo", () => {
    assert.deepEqual(spokenOf({ text: `${photoMark(A)} oi`, fotos: { [A]: "  Um\n quadro ", [B]: "outra" } }), { [A]: "Um quadro" });
    assert.deepEqual([spokenOf(null), spokenOf({ text: photoMark(A), fotos: { [A]: 3 } }), spokenOf({ text: photoMark(A), fotos: "x" })], [{}, {}, {}]);
    assert.equal(spokenOf({ text: photoMark(A), fotos: { [A]: "a".repeat(900) } })[A].length, MAX_SAID);
    assert.equal(saidOfPhotos({ text: `${photoMark(A)} ${photoMark(B)}`, fotos: { [A]: "Sol", [B]: "Mar" } }), "Sol · Mar");
    assert.equal(saidOfPhotos({ text: photoMark(A) }), "");
  });

  it("a pessoa corrige; o texto, a hora e as outras fotos ficam; vai no backup e volta", () => {
    const c = home();
    const p = c.folha(`Casa ${photoMark(A)}`);
    const { updated } = p;
    assert.deepEqual(c.store.saveFoto(p.id, A, " Portão novo ").fotos, { [A]: "Portão novo" });
    assert.equal(p.updated, updated);
    assert.throws(() => c.store.saveFoto(p.id, B, "x"), { code: "gone" });
    assert.throws(() => c.store.saveFoto("naoexiste1", A, "x"), { code: "gone" });
    assert.equal(c.store.savePage({ id: p.id, text: `Casa nova ${photoMark(A)}` }).fotos[A], "Portão novo", "escrever na folha não apaga");
    assert.equal(c.store.savePage({ block: "casa000001", text: photoMark(A), fotos: { [A]: "Voltou", [B]: "não" } }).fotos[A], "Voltou", "a folha que volta pelo Desfazer");
    assert.deepEqual(normalize(JSON.parse(JSON.stringify(c.store.data))).pages.map((x) => x.fotos), [{ [A]: "Portão novo" }, { [A]: "Voltou" }]);
    // ao abrir, a foto que saiu da folha leva a descrição
    c.store.savePage({ id: p.id, text: "Casa sem foto" });
    stashes(c.dir, "dados", c.store.data);
    assert.deepEqual(new Store(c.dir, c.log).data.pages.map((x) => x.fotos), [{}, { [A]: "Voltou" }]);
  });
});

describe("a busca", () => {
  const A = "ab12cd3h";
  const block = { id: "casa000001", name: "Casa" };
  const lightPower = { id: "p1", block: block.id, text: `Eletricista\nLigar na segunda ${photoMark(A)}`, fotos: { [A]: LIGHT }, updated: 2, created: 2, times: [] };
  const bath = { id: "p2", block: block.id, text: "Trocar o chuveiro", updated: 1, created: 1, times: [] };

  it("a da tela: acha pela foto e mostra o que há nela", () => {
    const sheets = [lightPower, bath].map((p) => ({ b: block, p }));
    assert.deepEqual(search(sheets, "chuveiro").map((f) => f.p.id), ["p1", "p2"]);
    assert.deepEqual(search(sheets, "disjuntores segunda").map((f) => f.p.id), ["p1"], "uma palavra na foto e outra no texto");
    assert.equal(search(sheets, "geladeira").length, 0);
    assert.equal(excerptOf(lightPower, "chuveiro"), `Na foto: ${LIGHT}`);
    assert.equal(excerptOf(lightPower, "segunda"), "Ligar na segunda");
    // de várias fotos, a que tem a palavra; numa descrição comprida, o pedaço dela
    const beach = { ...lightPower, text: `${lightPower.text} ${photoMark("ab12cd3v")}`, fotos: { [A]: "Portão novo", ab12cd3v: LIGHT } };
    assert.equal(excerptOf({ ...beach }, "chuveiro segunda"), `Na foto: ${LIGHT}`);
    assert.equal(excerptOf({ ...beach, fotos: { ab12cd3v: `${"Uma parede branca. ".repeat(6)}${LIGHT}` } }, "quadro"), `Na foto: …branca. Uma parede branca. ${LIGHT}`);
    assert.equal(excerptOf({ ...lightPower, text: `Os disjuntores e o quadro ${photoMark(A)}` }, "nomes dos disjuntores"), `Na foto: ${LIGHT}`);
    assert.equal(excerptOf(bath, "chuveiro"), "");
  });

  it("a do CorrerIA: buscar, ler_folha e corrigir pelo editar_folha", () => {
    const c = home();
    const p = c.folha(lightPower.text);
    c.store.saveFoto(p.id, A, LIGHT);
    const uses = (name, args) => callTool(name, args, { store: c.store }).texto;
    const didFind = JSON.parse(uses("buscar", { texto: "chuveiro" }));
    assert.deepEqual([didFind.encontradas, didFind.folhas[0].trecho], [1, `Na foto: ${LIGHT}`]);
    assert.equal(JSON.parse(uses("buscar", { texto: "segunda" })).folhas[0].trecho.includes("Na foto"), false);
    assert.deepEqual(JSON.parse(uses("ler_folha", { folha: p.id })).fotos, [{ foto: A, o_que_ha: LIGHT }]);
    assert.match(uses("editar_folha", { folha: p.id, foto: `[Foto ${A}]`, o_que_ha: "Portão" }), /^Alterada \(o que há na foto\)/);
    assert.match(uses("editar_folha", { folha: p.id, trocar: "segunda", por: "terça", foto: A, o_que_ha: "Portão novo" }), /^Alterada \(um trecho; o que há na foto\)/);
    assert.deepEqual([p.fotos[A], p.text.includes("terça")], ["Portão novo", true]);
    assert.throws(() => uses("editar_folha", { folha: p.id, foto: A }), /vêm juntos/);
    assert.throws(() => uses("editar_folha", { folha: p.id, o_que_ha: "x" }), /vêm juntos/);
    assert.throws(() => uses("editar_folha", { folha: p.id, foto: "ab12cd3v", o_que_ha: "x" }), /não está na folha/);
    assert.throws(() => uses("editar_folha", { folha: p.id }), /foto e o_que_ha/);
    const without = c.folha("Só texto");
    assert.equal("fotos" in JSON.parse(uses("ler_folha", { folha: without.id })), false);
    assert.ok(listTools(featuresOf({})).ferramentas.find((f) => f.nome === "editar_folha").entrada.properties.o_que_ha);
  });

  it("as opções pelo CorrerIA", () => {
    const c = home({ app: {} });
    const uses = (name, args) => callTool(name, args, { store: c.store, aplicar: (x) => c.store.saveSettings(x) }).texto;
    assert.equal(JSON.parse(uses("opcoes", {})).procurar_nas_fotos, false);
    assert.match(uses("mudar_opcoes", { procurar_nas_fotos: true }), /Procurar nas fotos ligado/i);
    assert.equal(JSON.parse(uses("opcoes", {})).procurar_nas_fotos, true);
    assert.match(uses("mudar_opcoes", { procurar_nas_fotos: false }), /Procurar nas fotos desligado/i);
    assert.deepEqual(c.store.data.app, {});
  });
});

describe("a IA", () => {
  const mk = (data, { ready = true, media = tmpDir("memoria-olhar-ia-") } = {}) => {
    const requests = [];
    const send = async (m) => {
      if (m.type === "get_states") return [{ entity_id: "ai_task.olho", state: "unknown", attributes: { friendly_name: "Olho", supported_features: 3 } }];
      if (m.type !== "call_service") return {};
      requests.push(m.service_data);
      return { response: { data: data } };
    };
    return { ai: new AI({ ha: { ready, send, log: fakeLog() }, log: fakeLog(), mediaDir: media, selected: () => "", selectedPhotos: () => "" }), pedidos: requests };
  };

  it("uma foto por pedido, com a guarda, e o que volta numa linha", async () => {
    const { ai, pedidos: requests } = mk({ ha: "Quadro de luz. ", escrito: "Chuveiro,\nCozinha" });
    const r = await ai.olhar(jpeg("x"));
    assert.deepEqual([r.texto, r.provider], ["Quadro de luz. Escrito: Chuveiro, Cozinha", "Olho"]);
    assert.equal(requests[0].task_name, "MemorIA: Descrever foto da folha");
    assert.equal(requests[0].attachments.length, 1);
    assert.ok(requests[0].instructions.startsWith(MATERIAL_ONLY) && /Nunca copie senha/.test(requests[0].instructions));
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
    const c = await enable({ blocks, pages: [] }, { env: { MEMORIA_OLHAR_MS: "30" } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    await ana("settings/save", { app: { fotos_ia: true } });
    const send = async (extra) => (await (await fetch(`${c.url}/api/foto`, { method: "POST", headers: { "content-type": "image/jpeg" }, body: jpeg(extra) })).json()).id;
    const [photo, secret] = [await send("a"), await send("b")];
    const hidden = await ana("page/save", { page: { block: "segredo001", text: photoMark(secret) } });
    const p = await ana("page/save", { page: { block: "casa000001", text: `Luz ${photoMark(photo)}` } });
    const arrived = await until(() => beto.avisos.find((e) => e.kind === "page" && e.page.id === p.id && (e.page.fotos || {})[photo]));
    assert.ok(arrived.page.fotos[photo].length > 3);
    assert.equal(arrived.quem, undefined, "ninguém escreveu na folha");
    const usage = await ana("usage");
    assert.match(JSON.stringify(usage), /olhar/);
    assert.deepEqual((await beto("page/foto", { page_id: p.id, foto: photo, texto: "Quadro de luz" })).fotos, { [photo]: "Quadro de luz" });
    await assert.rejects(beto("page/foto", { page_id: hidden.id, foto: secret, texto: "x" }));
    assert.equal((await ana("bootstrap")).data.pages.find((x) => x.id === hidden.id).fotos, undefined);
    assert.equal(beto.avisos.some((e) => e.page && e.page.id === hidden.id), false);
  });
});
