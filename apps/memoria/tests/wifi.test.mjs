// A rede e a senha que uma folha mostra num QR Code. O texto do desenho, o que o caderno guarda (data.wifi, fora da folha), quem recebe, o PDF de
// imprimir, o cartão e a janela; e que a senha, um segredo da casa, não sai por mais lugar nenhum. O desenho do QR Code: qr.test.mjs; a folha
// apagada e o Desfazer: save.test.mjs. Uma casa inventada.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { controls, click, fire, render, text } from "./_lit.mjs";
import { html, nothing } from "../frontend/vendor/lit-all.min.js";
import { MAX_NETWORK, MAX_PASSWORD, MIN_PASSWORD, wifiError, cleanWifi, wifiQr, qrText, wifiOf } from "../rootfs/app/services/wifi.js";
import { bands, MARGIN, matrix } from "../rootfs/app/reports/qr.js";
import { wifiPdf } from "../rootfs/app/reports/wifi-pdf.js";
import { noticeFor, withOthers, fromOutside, seenItems } from "../rootfs/app/services/private.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { readZip } from "../rootfs/app/shared/zip.js";
import { toCSV, toMarkdown } from "../rootfs/app/data/data.js";
import { annotations, reportHtml } from "../rootfs/app/reports/report.js";
import { homeBlocks, excerpts } from "../rootfs/app/integrations/shared-now.js";
import { blockMarkdown } from "../rootfs/app/integrations/notebook.js";
import { callTool, TOOLS } from "../rootfs/app/ai/tools.js";
import { PASSWORD_GOES, WifiMixin } from "../frontend/src/screens/wifi.js";
import { home } from "./fixtures/home.mjs";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";
import { problems } from "./_pdf.mjs";

after(close);
const [IDEAS, VACATION, GROCERY, ITEM_LIST] = ["ideias00001", "pg000000005", "mercado0001", "pg000000001"];
const WIFI = { rede: "Casa Aurora Visitas", senha: "cafe-quente" };
const TEXT = "WIFI:T:WPA;S:Casa Aurora Visitas;P:cafe-quente;;";
function storageBox(data = home(Date.now())) {
  const s = new Store(tmpDir("memoria-wifi-"), fakeLog());
  s.replaceAll(data, "teste");
  return s;
}

describe("a rede e a senha", () => {
  it("o texto que a câmera entende, com os sinais protegidos", () => {
    assert.equal(qrText(WIFI), TEXT);
    assert.equal(qrText({ rede: "Visita" }), "WIFI:T:nopass;S:Visita;;");
    assert.equal(qrText({ ...WIFI, oculta: true }), "WIFI:T:WPA;S:Casa Aurora Visitas;P:cafe-quente;H:true;;");
    assert.equal(qrText({ rede: 'a;b,c:d\\e"f', senha: 'x\\y;z,w:"' }), 'WIFI:T:WPA;S:a\\;b\\,c\\:d\\\\e\\"f;P:x\\\\y\\;z\\,w\\:\\";;');
    assert.deepEqual(wifiQr(WIFI), matrix(TEXT));
  });

  it("o que falta, dito para a pessoa, no campo certo", () => {
    const error = (x) => (wifiError(x) ? [wifiError(x).campo, wifiError(x).texto] : null);
    assert.deepEqual(error(), ["rede", "Escreva o nome da rede."]);
    assert.deepEqual(error({ rede: "  ", senha: "cafe-quente" }), ["rede", "Escreva o nome da rede."]);
    assert.deepEqual(error({ rede: "é".repeat(MAX_NETWORK / 2 + 1), aberta: true }), ["rede", "O nome da rede é longo demais. Confira no roteador."], "o limite é em bytes");
    assert.equal(error({ rede: "é".repeat(MAX_NETWORK / 2), aberta: true }), null);
    assert.deepEqual(error({ rede: "Visita", senha: " " }), ["senha", "Escreva a senha ou escolha Sem senha."]);
    assert.deepEqual(error({ rede: "Visita", senha: "x".repeat(MIN_PASSWORD - 1) }), ["senha", "A senha do Wi-Fi tem pelo menos 8 letras ou números."]);
    assert.deepEqual(error({ rede: "Visita", senha: "x".repeat(MAX_PASSWORD + 1) }), ["senha", "A senha do Wi-Fi tem no máximo 63 letras ou números."]);
    assert.equal(error({ ...WIFI }), null);
    assert.equal(error({ rede: "Visita", senha: "", aberta: true }), null);
  });

  it("o que fica guardado: só o que serve", () => {
    assert.deepEqual(wifiOf({ rede: " Casa Aurora Visitas ", senha: " cafe-quente\n", oculta: 1, outra: "x" }), WIFI);
    assert.deepEqual(wifiOf({ rede: "Visita", senha: "", oculta: true }), { rede: "Visita", oculta: true });
    for (const x of [null, "Visita", {}, { rede: 7 }, { rede: "Visita", senha: "curta" }]) assert.equal(wifiOf(x), null);
    assert.deepEqual(cleanWifi({ a: WIFI, b: WIFI, c: { rede: "" } }, new Set(["a", "c"])), { a: WIFI });
    for (const x of [null, undefined, "x", 3]) assert.deepEqual(cleanWifi(x, new Set(["a"])), {});
  });
});

describe("no caderno", () => {
  it("põe, muda e tira; o que falta é recusado", () => {
    const s = storageBox();
    assert.deepEqual(s.saveWifi(ITEM_LIST, { ...WIFI, oculta: false }), WIFI);
    assert.deepEqual(s.saveWifi(ITEM_LIST, { rede: "Visita", oculta: true }), { rede: "Visita", oculta: true });
    assert.throws(() => s.saveWifi(ITEM_LIST, { rede: "" }), { message: "Escreva o nome da rede.", code: "invalid_format" });
    assert.throws(() => s.saveWifi(ITEM_LIST, { rede: "Visita", senha: "curta" }), /pelo menos 8/);
    assert.deepEqual(s.data.wifi, { [ITEM_LIST]: { rede: "Visita", oculta: true } }, "o de antes fica");
    assert.equal(s.saveWifi(ITEM_LIST, null), null);
    assert.deepEqual(s.data.wifi, {});
    for (const id of ["naoexiste01", "__proto__", ""]) assert.throws(() => s.saveWifi(id, WIFI), { code: "gone" });
  });

  it("fica fora da folha, e volta do arquivo, de um backup e de uma versão anterior", () => {
    const s = storageBox();
    s.saveWifi(ITEM_LIST, WIFI);
    assert.equal(JSON.stringify([s.page(ITEM_LIST), s.block(GROCERY)]).includes("cafe-quente"), false);
    const backup = JSON.parse(JSON.stringify(s.data));
    assert.deepEqual(normalize(backup).wifi, { [ITEM_LIST]: WIFI });
    const dir = tmpDir("memoria-wifi-");
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify({ ...backup, wifi: { ...backup.wifi, naoexiste01: WIFI } }));
    assert.deepEqual(new Store(dir, fakeLog()).data.wifi, { [ITEM_LIST]: WIFI }, "de uma folha que não existe, não");
    const { wifi, ...old } = backup;
    assert.deepEqual(normalize(old).wifi, {}, "um backup de antes desta versão");
    s.replaceAll(backup, "restaurar");
    assert.deepEqual(s.data.wifi, { [ITEM_LIST]: WIFI });
  });

  it("sai com a folha, com o bloco e no Começar do zero, e não vai para os Apagados", () => {
    const s = storageBox();
    s.saveWifi(ITEM_LIST, WIFI);
    s.saveWifi(VACATION, WIFI);
    s.deletePage(ITEM_LIST);
    assert.deepEqual(Object.keys(s.data.wifi), [VACATION]);
    s.deleteBlock(IDEAS);
    assert.deepEqual(s.data.wifi, {});
    assert.equal(JSON.stringify(s.guardados).includes("cafe-quente"), false);
    const other = storageBox();
    other.saveWifi(ITEM_LIST, WIFI);
    other.replaceAll(other.erase(), "começar do zero");
    assert.deepEqual(other.data.wifi, {});
  });
});

describe("Só eu vejo", () => {
  const data = () => {
    const d = home(Date.now());
    Object.assign(d.blocks.find((b) => b.id === IDEAS), { so: "u-ana", owner: "Ana" });
    return normalize({ ...d, wifi: { [VACATION]: WIFI, [ITEM_LIST]: { rede: "Visita" } } });
  };

  it("cada um recebe o Wi-Fi das folhas que vê", () => {
    const d = data();
    assert.deepEqual([Object.keys(seenItems(d, "u-ana").wifi).length, seenItems(d, "u-beto").wifi], [2, { [ITEM_LIST]: { rede: "Visita" } }]);
    const beto = (e, before) => noticeFor(e, d, "u-beto", before);
    assert.equal(beto({ kind: "wifi", id: VACATION, wifi: WIFI }), null);
    const its = { kind: "wifi", id: ITEM_LIST, wifi: { rede: "Visita" } };
    assert.equal(beto(its), its);
    const isOpen = { ...d, blocks: d.blocks.map(({ so, ...b }) => b) };
    const back = noticeFor({ kind: "block", block: isOpen.blocks.find((b) => b.id === IDEAS) }, isOpen, "u-beto", { so: "u-ana" });
    assert.deepEqual(back.wifi, { [VACATION]: WIFI }, "a Ana desligou: vem com o bloco");
  });

  it("de fora da tela, o Wi-Fi não existe, de bloco nenhum", () => {
    const s = storageBox(data());
    const f = fromOutside(s);
    assert.deepEqual([f.data.wifi, Object.keys(s.data.wifi).length], [{}, 2]);
    assert.throws(() => f.saveWifi(VACATION, WIFI), /bloco não existe/);
  });

  it("quem restaura não apaga o Wi-Fi que é só de outra pessoa", () => {
    const d = data();
    const newItem = normalize({ ...home(Date.now()), blocks: [{ id: "novo0000001", name: "Novo" }], pages: [] });
    assert.deepEqual(withOthers(newItem, d, "u-beto").wifi, { [VACATION]: WIFI });
    assert.deepEqual(withOthers({ ...newItem, wifi: undefined }, { ...d, wifi: undefined }, "u-beto").wifi, {});
  });
});

describe("o PDF de imprimir", () => {
  it("uma folha A4 com o QR Code inteiro, sem a senha escrita e sem o nome da rede no título do arquivo", () => {
    const buf = wifiPdf(WIFI);
    assert.deepEqual(problems(buf), [], "o QR Code diz ao leitor de tela o que é");
    assert.equal(buf.subarray(0, 5).toString(), "%PDF-");
    const uncooked = buf.toString("latin1"); // o que a página desenha vai sem compressão
    assert.equal((uncooked.match(/\/Type \/Page\b/g) || []).length, 1);
    const m = matrix(TEXT);
    const rets = [...uncooked.matchAll(/([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+) re\b/g)].map((r) => r.slice(1).map(Number));
    // o primeiro é o fundo branco, com a margem; os outros, as faixas escuras: de volta aos quadradinhos
    const [background, ...darkTones] = rets;
    const step = background[2] / (m.length + 2 * MARGIN);
    assert.ok(Number.isInteger(step) && step >= 6, `o passo ${step}`);
    assert.equal(darkTones.length, bands(m).length);
    const top = Math.max(background[1], background[1] + background[3]);
    const readData = m.map((l) => l.map(() => false));
    for (const [x, y, l, a] of darkTones) {
      const col = Math.round((x - background[0]) / step) - MARGIN, lin = Math.round((top - Math.max(y, y + a)) / step) - MARGIN;
      for (let k = 0; k < Math.round(l / step); k++) readData[lin][col + k] = true;
    }
    assert.deepEqual(readData, m.map((l) => [...l].map(Boolean)));
    assert.match(uncooked, /\/Title \(Wi-Fi da visita [^)]* MemorIA\)/);
    assert.deepEqual([(uncooked.match(/Casa Aurora Visitas/g) || []).length, uncooked.includes("cafe-quente")], [1, false], "o nome embaixo do desenho; a senha, em lugar nenhum");
  });

  it("o nome de rede mais comprido cabe, e a rede aberta também", () => {
    for (const w of [{ rede: "W".repeat(32), senha: "x".repeat(63) }, { rede: "Visita" }]) assert.ok(wifiPdf(w).length > 1000);
  });
});

describe("a senha não sai por mais lugar nenhum", () => {
  it("nas ferramentas do CorrerIA, no CSV, no texto do bloco, no Relatório, nos outros apps e no Gemini Notebook", () => {
    const s = storageBox();
    s.saveWifi(ITEM_LIST, WIFI);
    s.savePage({ id: ITEM_LIST, text: "Para a visita\n☐ Toalha" });
    const cleaned = (x, where) => {
      const t = typeof x === "string" ? x : JSON.stringify(x);
      assert.ok(t && t.length > 1, where);
      assert.equal(/cafe-quente|Casa Aurora/.test(t), false, where);
    };
    for (const store of [s, fromOutside(s)])
      for (const f of TOOLS.filter((x) => !x.grava)) {
        const asks = { bloco: "Mercado", folha: ITEM_LIST, texto: "cafe-quente" };
        const arguments_ = Object.fromEntries(Object.keys(f.entrada.properties).filter((k) => k in asks).map((k) => [k, asks[k]]));
        let exit;
        try {
          exit = callTool(f.nome, arguments_, { store: store, now: new Date() }).texto;
        } catch (err) {
          exit = err.message;
        }
        // a busca repete a palavra procurada: o que não pode vir é a rede
        assert.equal(/Casa Aurora|WIFI:T/.test(exit), false, f.nome);
      }
    const d = s.data, block = s.block(GROCERY);
    cleaned(toCSV(d).toString(), "CSV");
    cleaned(toMarkdown(d, block, d.periods), "o .md do bloco");
    cleaned(reportHtml(annotations(d, {})), "Relatório");
    cleaned(excerpts(d, { person: "Ana" }), "o Agora dos outros apps");
    cleaned(homeBlocks(d, {}), "os blocos para os outros apps");
    cleaned(blockMarkdown(d, block), "Gemini Notebook");
    cleaned(JSON.stringify(s.page(ITEM_LIST)), "a folha, de onde a busca e a Conversa leem");
  });

  it("nenhum arquivo além destes toca em data.wifi", () => {
    const root = new URL("../rootfs/app/", import.meta.url);
    const who = fs.readdirSync(root).filter((f) => /\bwifi\b/i.test(fs.readFileSync(new URL(f, root), "utf8")));
    assert.deepEqual(who.sort(), ["data/store.js", "reports/wifi-pdf.js", "routes/http.js", "routes/pages.js", "routes/report.js", "routes/session.js", "server.js", "services/private.js", "services/wifi.js"]);
  });
});

describe("no servidor", () => {
  it("chega nas telas de quem vê a folha, imprime só para quem a vê, vai no backup e some com ela", async () => {
    const d = home(Date.now());
    Object.assign(d.blocks.find((b) => b.id === IDEAS), { so: "u-ana", owner: "Ana" });
    const c = await enable({ ...d, app: { correria: true } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const src = (screen, kind) => screen.avisos.filter((e) => e.kind === kind);
    const grab = (path, who) => fetch(`${c.url}/${path}`, { headers: { "x-remote-user-id": who } });

    assert.deepEqual(await ana("wifi/save", { page_id: ITEM_LIST, wifi: WIFI }), WIFI);
    await until(() => src(beto, "wifi").length);
    assert.deepEqual(src(beto, "wifi")[0], { kind: "wifi", id: ITEM_LIST, wifi: WIFI });
    await ana("wifi/save", { page_id: VACATION, wifi: { ...WIFI, oculta: true } });
    await assert.rejects(beto("wifi/save", { page_id: VACATION, wifi: WIFI }));
    await assert.rejects(ana("wifi/save", { page_id: ITEM_LIST, wifi: { rede: "Visita", senha: "curta" } }), { code: "invalid_format", message: /pelo menos 8/ });
    await assert.rejects(ana("wifi/save", { page_id: "naoexiste01", wifi: WIFI }), { code: "gone" });
    await assert.rejects(ana("wifi/save", {}), { code: "gone" });
    assert.deepEqual((await ana("bootstrap")).data.wifi, { [ITEM_LIST]: WIFI, [VACATION]: { ...WIFI, oculta: true } });
    assert.deepEqual((await beto("bootstrap")).data.wifi, { [ITEM_LIST]: WIFI });
    assert.equal(src(beto, "wifi").length, 1, "o da folha que é só da Ana não chega ao Beto");

    const pdf = await grab(`wifi.pdf?folha=${ITEM_LIST}`, "u-beto");
    assert.deepEqual([pdf.status, pdf.headers.get("content-type"), pdf.headers.get("cache-control"), pdf.headers.get("content-disposition")], [200, "application/pdf", "no-store", 'attachment; filename="wifi-da-visita.pdf"']);
    assert.equal(Buffer.from(await pdf.arrayBuffer()).subarray(0, 5).toString(), "%PDF-");
    for (const [path, who] of [[`wifi.pdf?folha=${VACATION}`, "u-beto"], ["wifi.pdf?folha=__proto__", "u-ana"], ["wifi.pdf", "u-ana"], ["wifi.pdf?folha=pg000000002", "u-ana"]]) {
      const r = await grab(path, who);
      assert.deepEqual([r.status, await r.text()], [404, "Esta folha não tem Wi-Fi."], `${path} ${who}`);
    }

    // a folha muda para um bloco que o Beto vê: o Wi-Fi dela chega também
    beto.avisos.length = 0;
    await ana("page/save", { page: { id: VACATION, block: GROCERY } });
    await until(() => src(beto, "wifi").length);
    assert.deepEqual([src(beto, "page")[0].page.id, src(beto, "wifi")[0].wifi.rede], [VACATION, "Casa Aurora Visitas"]);

    // no Exportar e no backup, sim; nas ferramentas, no arquivo dos outros apps e no registro, não
    assert.deepEqual(JSON.parse(await (await grab("api/export/json", "u-ana")).text()).wifi[ITEM_LIST], WIFI);
    const done = await ana("backups/create");
    const zip = fs.readFileSync(path.join(c.share, fs.readdirSync(c.share).find((f) => f.endsWith(".zip"))));
    assert.ok(done && readZip(zip).some((f) => f.data.toString("utf8").includes("cafe-quente")));
    for (const f of fs.readdirSync(c.share).filter((x) => x.endsWith(".json"))) assert.equal(/cafe-quente|Casa Aurora/.test(fs.readFileSync(path.join(c.share, f), "utf8")), false, f);
    const { chave: key } = JSON.parse(fs.readFileSync(path.join(c.share, "correria.json"), "utf8"));
    for (const [name, arguments_] of [["resumo", {}], ["ler_bloco", { bloco: "Mercado" }], ["ler_folha", { folha: ITEM_LIST }], ["agora", {}]]) {
      const r = await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_ }) });
      const t = await r.text();
      assert.deepEqual([r.status, /cafe-quente|Casa Aurora/.test(t)], [200, false], `${name}: ${t.slice(0, 200)}`);
    }

    // tirar, e apagar a folha
    beto.avisos.length = 0;
    assert.equal(await ana("wifi/save", { page_id: VACATION, wifi: null }), null);
    await until(() => src(beto, "wifi").length);
    assert.equal(src(beto, "wifi")[0].wifi, null);
    await ana("page/delete", { page_id: ITEM_LIST });
    assert.deepEqual((await ana("bootstrap")).data.wifi, {});
    assert.equal(JSON.stringify(await ana("apagados/list")).includes("cafe-quente"), false);
    await c.para();
  });
});

describe("a tela", () => {
  globalThis.matchMedia ??= () => ({ matches: false });
  /** A tela de mentira com a folha f1 (o que o memoria-app.js faz, em volta da mixin). */
  const open = (o = {}) => {
    class Base {
      _leave(p) {
        this.saiu = p;
      }
    }
    const t = Object.assign(new (WifiMixin(Base))(), {
      wifi: {}, avisos: [], pedidos: [], _senhaVista: "", _stores: 0, _missing: "",
      _page: (id) => (id === "f1" ? { id, text: "" } : undefined),
      _wifiOf: (id) => t.wifi[id],
      _putWifi(id, w) { if (w) t.wifi[id] = w; else delete t.wifi[id]; },
      _openSheet(s, f) { t._sheet = s; t._form = f; t._stores++; },
      _closeSheet() { t._sheet = null; t._stores++; },
      _setForm(f) { t._form = { ...t._form, ...f }; },
      _refuse(field) { t._missing = field; },
      _cursorNo(q) { t.cursor = q; },
      _showToast(text, action) { t.avisos.push(action ? `${text} [${action.label}]` : text); t.acao = action; },
      _flushSave: async (id) => t.pedidos.push(["folha", id]),
      _haptic() {}, _fullOn: () => false, _sheetHead: (name) => html`<h3>${name}</h3>`,
      api: { saveWifi: async (id, w) => (t.pedidos.push([id, w]), wifiOf(w)), wifiPdfUrl: (id) => `http://casa.exemplo/wifi.pdf?folha=${id}` },
      ...o,
    });
    return t;
  };

  it("o cartão: o QR Code, a rede, a senha escondida até tocar e o Imprimir", () => {
    const t = open();
    assert.equal(t._wifiCard("f1"), nothing);
    t.wifi.f1 = WIFI;
    assert.equal(text(t._wifiCard("f1")), "Casa Aurora Visitas •••••••• Mostrar a senha Imprimir");
    const h = render(t._wifiCard("f1")).html;
    const side = matrix(TEXT).length + 8;
    assert.ok(h.includes(`viewBox="0 0 ${side} ${side}"`) && h.includes('fill="#fff"') && h.includes('aria-label="QR Code do Wi-Fi Casa Aurora Visitas"'), "o fundo branco e a margem de 4");
    assert.equal(h.includes("cafe-quente"), false, "nem no meio do HTML");
    // o desenho, de volta aos quadradinhos
    const m = matrix(TEXT), readData = m.map((l) => l.map(() => false));
    for (const [, x, y, l] of h.matchAll(/M(\d+) (\d+)h(\d+)v1h-\3z/g)) for (let k = 0; k < +l; k++) readData[y - MARGIN][x - MARGIN + k] = true;
    assert.deepEqual(readData, m.map((l) => [...l].map(Boolean)));
    click(t._wifiCard("f1"), "Mostrar a senha");
    assert.equal(text(t._wifiCard("f1")), "Casa Aurora Visitas cafe-quente Esconder a senha Imprimir");
    click(t._wifiCard("f1"), "Esconder a senha");
    assert.equal(t._senhaVista, "");
    t._senhaVista = "f1";
    t._leave({ page: "f1" });
    assert.deepEqual([t._senhaVista, t.saiu], ["", { page: "f1" }], "ao sair da folha, escondida de novo");
    t.wifi.f1 = { rede: "Visita" };
    assert.equal(text(t._wifiCard("f1", false)), "Visita Sem senha Imprimir");
    t._fullOn = () => true;
    assert.equal(text(t._wifiCard("f1")), "Visita Sem senha", "na Tela cheia, sem o Imprimir");
  });

  it("os toques no cartão não abrem a folha para escrever", () => {
    const t = open();
    t.wifi.f1 = WIFI;
    const card = controls(t._wifiCard("f1"))[0];
    let hasStopped = 0;
    const e = (key) => ({ key, stopPropagation: () => hasStopped++ });
    card.on.click(e());
    for (const k of ["Enter", " ", "ArrowRight"]) card.on.keydown(e(k));
    assert.equal(hasStopped, 3);
  });

  it("o Imprimir baixa o PDF; na prévia, avisa", () => {
    const t = open();
    t.wifi.f1 = WIFI;
    assert.match(render(t._wifiCard("f1")).html, /href="http:\/\/casa\.exemplo\/wifi\.pdf\?folha=f1"/);
    const download = { preventDefault() {}, currentTarget: { href: "http://casa.exemplo/wifi.pdf", download: "wifi-da-visita.pdf" }, target: {} };
    globalThis.top ??= globalThis;
    click(t._wifiCard("f1"), "Imprimir", download);
    const previewData = open({ api: {} });
    previewData.wifi.f1 = WIFI;
    let held = 0;
    click(previewData._wifiCard("f1"), "Imprimir", { preventDefault: () => held++ });
    assert.deepEqual([previewData.avisos, held], [["Na prévia o PDF não é baixado."], 1]);
  });

  it("a janela: põe, com os avisos do que falta em cada campo", async () => {
    const t = open();
    t._openWifi("f1");
    assert.deepEqual([t._sheet, t._form.tem, t.cursor], ["wifi", false, undefined], "no celular nada abre o teclado sozinho");
    const v = () => t._renderWifi();
    assert.match(text(v()), /^Wi-Fi da visita Nome da rede Segurança Com senha Sem senha Senha Opções Rede escondida .* Quem vê o desenho entra na rede\. Prefira a rede de visitas do roteador\. Adicionar$/);
    await t._saveWifiCfg();
    assert.match(render(v()).html, /role="alert">Escreva o nome da rede\.</);
    const field = (name) => controls(v()).find((c) => c.attrs.includes(`data-obrigatorio="${name}"`));
    field("rede").on.input({ target: { value: "Casa Aurora Visitas" } });
    assert.equal(render(v()).html.includes("alert"), false, "escreveu: o aviso sai");
    field("rede").on.keydown({ key: "Enter" });
    await null;
    assert.match(render(v()).html, /role="alert">Escreva a senha ou escolha Sem senha\.</);
    field("senha").on.input({ target: { value: "cafe-quente" } });
    assert.match(render(v()).html, /id="wf-password" type="?password/);
    click(v(), "Mostrar a senha");
    assert.match(render(v()).html, /id="wf-password" type="?text/);
    fire(v(), "Rede escondida", "change", { target: { checked: true } });
    await t._saveWifiCfg();
    assert.deepEqual([t.pedidos, t.avisos, t._sheet], [[["folha", "f1"], ["f1", { ...WIFI, oculta: true }]], ["Wi-Fi na folha"], null]);
    assert.deepEqual(t.wifi.f1, { ...WIFI, oculta: true });
  });

  it("no computador, o cursor vai para o nome da rede; mudando, não", () => {
    const before = globalThis.matchMedia;
    globalThis.matchMedia = () => ({ matches: true });
    try {
      const t = open();
      t._openWifi("f1");
      assert.equal(t.cursor, '.sheet input[data-obrigatorio="rede"]');
      const another = open();
      another.wifi.f1 = WIFI;
      another._openWifi("f1");
      assert.equal(another.cursor, undefined);
    } finally {
      globalThis.matchMedia = before;
    }
  });

  it("muda para sem senha e salva; a senha de antes não fica", async () => {
    const t = open();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    assert.deepEqual([t._form.tem, t._form.senha, t._form.aberta], [true, "cafe-quente", false]);
    click(t._renderWifi(), "Sem senha");
    assert.equal(render(t._renderWifi()).html.includes("wf-password"), false);
    click(t._renderWifi(), "Salvar");
    await until(() => t.avisos.length);
    assert.deepEqual([t.avisos, t.wifi.f1], [["Wi-Fi salvo"], { rede: "Casa Aurora Visitas" }]);
  });

  it("não salva duas vezes; o que falha é dito e a janela fica; a que foi fechada no meio não volta", async () => {
    const t = open();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    t._form.busy = true;
    await t._saveWifiCfg();
    assert.deepEqual(t.pedidos, []);
    t._form.busy = false;
    t.api.saveWifi = async () => {
      throw new Error("Sem conexão com o MemorIA");
    };
    await t._saveWifiCfg();
    assert.deepEqual([t.avisos, t._sheet, t._form.busy], [["Não consegui salvar: Sem conexão com o MemorIA"], "wifi", false]);
    const slow = open();
    let release;
    slow.api.saveWifi = () => new Promise((ok) => (release = () => ok(WIFI)));
    slow._openWifi("f1");
    Object.assign(slow._form, WIFI);
    const saving = slow._saveWifiCfg();
    await until(() => release);
    slow._closeSheet();
    release();
    await saving;
    assert.deepEqual([slow.avisos, slow.wifi.f1], [[], WIFI], "salvou, sem fechar outra janela nem avisar por cima");
    slow._openWifi("f1");
    slow.api.saveWifi = () => new Promise((_, no) => (release = () => no(new Error("caiu"))));
    release = null;
    const another = slow._saveWifiCfg();
    await until(() => release);
    slow._closeSheet();
    release();
    await another;
    assert.deepEqual([slow.avisos, slow._form.busy], [["Não consegui salvar: caiu"], true]);
  });

  it("Tirar, com o Desfazer", async () => {
    const t = open();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    click(t._renderWifi(), "Tirar o Wi-Fi da folha");
    await until(() => t.avisos.length);
    assert.deepEqual([t.avisos, t.wifi, t._sheet], [["Wi-Fi tirado da folha [Desfazer]"], {}, null]);
    await t.acao.run();
    assert.deepEqual([t.avisos.at(-1), t.wifi], ["Wi-Fi de volta na folha", { f1: WIFI }]);
    t.api.saveWifi = async () => {
      throw new Error("caiu");
    };
    t._openWifi("f1");
    await t._removeWifi();
    assert.deepEqual([t.avisos.at(-1), t.wifi], ["Não consegui tirar: caiu", { f1: WIFI }]);
    await t._restoreWifi({ f1: WIFI });
    assert.equal(t.avisos.at(-1), "O Wi-Fi não voltou: caiu");
    delete t.wifi.f1;
    const before = t.avisos.length;
    await t._removeWifi();
    assert.equal(t.avisos.length, before, "já tinha saído em outro aparelho");
  });

  it("as confirmações de apagar dizem que a senha não fica em Apagados", () => {
    const app = fs.readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8");
    assert.equal(PASSWORD_GOES, "A senha do Wi-Fi não fica em Apagados.");
    assert.ok((app.match(/PASSWORD_GOES/g) || []).length >= 3, "na folha e no bloco");
  });
});
