// A rede e a senha que uma folha mostra num QR Code. O texto do desenho, o que o caderno guarda (data.wifi, fora da folha), quem recebe, o PDF de
// imprimir, o cartão e a janela; e que a senha, um segredo da casa, não sai por mais lugar nenhum. O desenho do QR Code: qr.test.mjs; a folha
// apagada e o Desfazer: salvar.test.mjs. Uma casa inventada.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { controls, click, fire, render, text } from "./_lit.mjs";
import { html, nothing } from "../frontend/vendor/lit-all.min.js";
import { MAX_REDE, MAX_SENHA, MIN_SENHA, erroDoWifi, limpaWifi, qrDoWifi, textoDoQr, wifiDe } from "../rootfs/app/services/wifi.js";
import { faixas, MARGEM, matriz } from "../rootfs/app/reports/qr.js";
import { wifiPdf } from "../rootfs/app/reports/wifi-pdf.js";
import { avisoPara, comOsDosOutros, deFora, vistos } from "../rootfs/app/services/privado.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { readZip } from "../rootfs/app/shared/zip.js";
import { toCSV, toMarkdown } from "../rootfs/app/data/data.js";
import { anotacoes, reportHtml } from "../rootfs/app/reports/report.js";
import { blocosDaCasa, trechos } from "../rootfs/app/integrations/integracao.js";
import { markdownDoBloco } from "../rootfs/app/integrations/notebook.js";
import { callTool, FERRAMENTAS } from "../rootfs/app/ai/ferramentas.js";
import { SENHA_SAI, WifiMixin } from "../frontend/src/screens/wifi.js";
import { casa } from "./fixtures/home.mjs";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { ate, fechar, ligar } from "./_servidor.mjs";
import { problems } from "./_pdf.mjs";

after(fechar);
const [IDEIAS, FERIAS, MERCADO, LISTA] = ["ideias00001", "pg000000005", "mercado0001", "pg000000001"];
const WIFI = { rede: "Casa Aurora Visitas", senha: "cafe-quente" };
const TEXTO = "WIFI:T:WPA;S:Casa Aurora Visitas;P:cafe-quente;;";
function armazem(dados = casa(Date.now())) {
  const s = new Store(tmpDir("memoria-wifi-"), fakeLog());
  s.replaceAll(dados, "teste");
  return s;
}

describe("a rede e a senha", () => {
  it("o texto que a câmera entende, com os sinais protegidos", () => {
    assert.equal(textoDoQr(WIFI), TEXTO);
    assert.equal(textoDoQr({ rede: "Visita" }), "WIFI:T:nopass;S:Visita;;");
    assert.equal(textoDoQr({ ...WIFI, oculta: true }), "WIFI:T:WPA;S:Casa Aurora Visitas;P:cafe-quente;H:true;;");
    assert.equal(textoDoQr({ rede: 'a;b,c:d\\e"f', senha: 'x\\y;z,w:"' }), 'WIFI:T:WPA;S:a\\;b\\,c\\:d\\\\e\\"f;P:x\\\\y\\;z\\,w\\:\\";;');
    assert.deepEqual(qrDoWifi(WIFI), matriz(TEXTO));
  });

  it("o que falta, dito para a pessoa, no campo certo", () => {
    const erro = (x) => (erroDoWifi(x) ? [erroDoWifi(x).campo, erroDoWifi(x).texto] : null);
    assert.deepEqual(erro(), ["rede", "Escreva o nome da rede."]);
    assert.deepEqual(erro({ rede: "  ", senha: "cafe-quente" }), ["rede", "Escreva o nome da rede."]);
    assert.deepEqual(erro({ rede: "é".repeat(MAX_REDE / 2 + 1), aberta: true }), ["rede", "O nome da rede é longo demais. Confira no roteador."], "o limite é em bytes");
    assert.equal(erro({ rede: "é".repeat(MAX_REDE / 2), aberta: true }), null);
    assert.deepEqual(erro({ rede: "Visita", senha: " " }), ["senha", "Escreva a senha ou escolha Sem senha."]);
    assert.deepEqual(erro({ rede: "Visita", senha: "x".repeat(MIN_SENHA - 1) }), ["senha", "A senha do Wi-Fi tem pelo menos 8 letras ou números."]);
    assert.deepEqual(erro({ rede: "Visita", senha: "x".repeat(MAX_SENHA + 1) }), ["senha", "A senha do Wi-Fi tem no máximo 63 letras ou números."]);
    assert.equal(erro({ ...WIFI }), null);
    assert.equal(erro({ rede: "Visita", senha: "", aberta: true }), null);
  });

  it("o que fica guardado: só o que serve", () => {
    assert.deepEqual(wifiDe({ rede: " Casa Aurora Visitas ", senha: " cafe-quente\n", oculta: 1, outra: "x" }), WIFI);
    assert.deepEqual(wifiDe({ rede: "Visita", senha: "", oculta: true }), { rede: "Visita", oculta: true });
    for (const x of [null, "Visita", {}, { rede: 7 }, { rede: "Visita", senha: "curta" }]) assert.equal(wifiDe(x), null);
    assert.deepEqual(limpaWifi({ a: WIFI, b: WIFI, c: { rede: "" } }, new Set(["a", "c"])), { a: WIFI });
    for (const x of [null, undefined, "x", 3]) assert.deepEqual(limpaWifi(x, new Set(["a"])), {});
  });
});

describe("no caderno", () => {
  it("põe, muda e tira; o que falta é recusado", () => {
    const s = armazem();
    assert.deepEqual(s.saveWifi(LISTA, { ...WIFI, oculta: false }), WIFI);
    assert.deepEqual(s.saveWifi(LISTA, { rede: "Visita", oculta: true }), { rede: "Visita", oculta: true });
    assert.throws(() => s.saveWifi(LISTA, { rede: "" }), { message: "Escreva o nome da rede.", code: "invalid_format" });
    assert.throws(() => s.saveWifi(LISTA, { rede: "Visita", senha: "curta" }), /pelo menos 8/);
    assert.deepEqual(s.data.wifi, { [LISTA]: { rede: "Visita", oculta: true } }, "o de antes fica");
    assert.equal(s.saveWifi(LISTA, null), null);
    assert.deepEqual(s.data.wifi, {});
    for (const id of ["naoexiste01", "__proto__", ""]) assert.throws(() => s.saveWifi(id, WIFI), { code: "gone" });
  });

  it("fica fora da folha, e volta do arquivo, de um backup e de uma versão anterior", () => {
    const s = armazem();
    s.saveWifi(LISTA, WIFI);
    assert.equal(JSON.stringify([s.page(LISTA), s.block(MERCADO)]).includes("cafe-quente"), false);
    const copia = JSON.parse(JSON.stringify(s.data));
    assert.deepEqual(normalize(copia).wifi, { [LISTA]: WIFI });
    const dir = tmpDir("memoria-wifi-");
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify({ ...copia, wifi: { ...copia.wifi, naoexiste01: WIFI } }));
    assert.deepEqual(new Store(dir, fakeLog()).data.wifi, { [LISTA]: WIFI }, "de uma folha que não existe, não");
    const { wifi, ...antigo } = copia;
    assert.deepEqual(normalize(antigo).wifi, {}, "um backup de antes desta versão");
    s.replaceAll(copia, "restaurar");
    assert.deepEqual(s.data.wifi, { [LISTA]: WIFI });
  });

  it("sai com a folha, com o bloco e no Começar do zero, e não vai para os Apagados", () => {
    const s = armazem();
    s.saveWifi(LISTA, WIFI);
    s.saveWifi(FERIAS, WIFI);
    s.deletePage(LISTA);
    assert.deepEqual(Object.keys(s.data.wifi), [FERIAS]);
    s.deleteBlock(IDEIAS);
    assert.deepEqual(s.data.wifi, {});
    assert.equal(JSON.stringify(s.guardados).includes("cafe-quente"), false);
    const outro = armazem();
    outro.saveWifi(LISTA, WIFI);
    outro.replaceAll(outro.erase(), "começar do zero");
    assert.deepEqual(outro.data.wifi, {});
  });
});

describe("Só eu vejo", () => {
  const dados = () => {
    const d = casa(Date.now());
    Object.assign(d.blocks.find((b) => b.id === IDEIAS), { so: "u-ana", owner: "Ana" });
    return normalize({ ...d, wifi: { [FERIAS]: WIFI, [LISTA]: { rede: "Visita" } } });
  };

  it("cada um recebe o Wi-Fi das folhas que vê", () => {
    const d = dados();
    assert.deepEqual([Object.keys(vistos(d, "u-ana").wifi).length, vistos(d, "u-beto").wifi], [2, { [LISTA]: { rede: "Visita" } }]);
    const beto = (e, antes) => avisoPara(e, d, "u-beto", antes);
    assert.equal(beto({ kind: "wifi", id: FERIAS, wifi: WIFI }), null);
    const dela = { kind: "wifi", id: LISTA, wifi: { rede: "Visita" } };
    assert.equal(beto(dela), dela);
    const aberto = { ...d, blocks: d.blocks.map(({ so, ...b }) => b) };
    const volta = avisoPara({ kind: "block", block: aberto.blocks.find((b) => b.id === IDEIAS) }, aberto, "u-beto", { so: "u-ana" });
    assert.deepEqual(volta.wifi, { [FERIAS]: WIFI }, "a Ana desligou: vem com o bloco");
  });

  it("de fora da tela, o Wi-Fi não existe, de bloco nenhum", () => {
    const s = armazem(dados());
    const f = deFora(s);
    assert.deepEqual([f.data.wifi, Object.keys(s.data.wifi).length], [{}, 2]);
    assert.throws(() => f.saveWifi(FERIAS, WIFI), /bloco não existe/);
  });

  it("quem restaura não apaga o Wi-Fi que é só de outra pessoa", () => {
    const d = dados();
    const novo = normalize({ ...casa(Date.now()), blocks: [{ id: "novo0000001", name: "Novo" }], pages: [] });
    assert.deepEqual(comOsDosOutros(novo, d, "u-beto").wifi, { [FERIAS]: WIFI });
    assert.deepEqual(comOsDosOutros({ ...novo, wifi: undefined }, { ...d, wifi: undefined }, "u-beto").wifi, {});
  });
});

describe("o PDF de imprimir", () => {
  it("uma folha A4 com o QR Code inteiro, sem a senha escrita e sem o nome da rede no título do arquivo", () => {
    const buf = wifiPdf(WIFI);
    assert.deepEqual(problems(buf), [], "o QR Code diz ao leitor de tela o que é");
    assert.equal(buf.subarray(0, 5).toString(), "%PDF-");
    const cru = buf.toString("latin1"); // o que a página desenha vai sem compressão
    assert.equal((cru.match(/\/Type \/Page\b/g) || []).length, 1);
    const m = matriz(TEXTO);
    const rets = [...cru.matchAll(/([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+) re\b/g)].map((r) => r.slice(1).map(Number));
    // o primeiro é o fundo branco, com a margem; os outros, as faixas escuras: de volta aos quadradinhos
    const [fundo, ...escuros] = rets;
    const passo = fundo[2] / (m.length + 2 * MARGEM);
    assert.ok(Number.isInteger(passo) && passo >= 6, `o passo ${passo}`);
    assert.equal(escuros.length, faixas(m).length);
    const topo = Math.max(fundo[1], fundo[1] + fundo[3]);
    const lido = m.map((l) => l.map(() => false));
    for (const [x, y, l, a] of escuros) {
      const col = Math.round((x - fundo[0]) / passo) - MARGEM, lin = Math.round((topo - Math.max(y, y + a)) / passo) - MARGEM;
      for (let k = 0; k < Math.round(l / passo); k++) lido[lin][col + k] = true;
    }
    assert.deepEqual(lido, m.map((l) => [...l].map(Boolean)));
    assert.match(cru, /\/Title \(Wi-Fi da visita [^)]* MemorIA\)/);
    assert.deepEqual([(cru.match(/Casa Aurora Visitas/g) || []).length, cru.includes("cafe-quente")], [1, false], "o nome embaixo do desenho; a senha, em lugar nenhum");
  });

  it("o nome de rede mais comprido cabe, e a rede aberta também", () => {
    for (const w of [{ rede: "W".repeat(32), senha: "x".repeat(63) }, { rede: "Visita" }]) assert.ok(wifiPdf(w).length > 1000);
  });
});

describe("a senha não sai por mais lugar nenhum", () => {
  it("nas ferramentas do CorrerIA, no CSV, no texto do bloco, no Relatório, nos outros apps e no Gemini Notebook", () => {
    const s = armazem();
    s.saveWifi(LISTA, WIFI);
    s.savePage({ id: LISTA, text: "Para a visita\n☐ Toalha" });
    const limpo = (x, onde) => {
      const t = typeof x === "string" ? x : JSON.stringify(x);
      assert.ok(t && t.length > 1, onde);
      assert.equal(/cafe-quente|Casa Aurora/.test(t), false, onde);
    };
    for (const loja of [s, deFora(s)])
      for (const f of FERRAMENTAS.filter((x) => !x.grava)) {
        const pede = { bloco: "Mercado", folha: LISTA, texto: "cafe-quente" };
        const argumentos = Object.fromEntries(Object.keys(f.entrada.properties).filter((k) => k in pede).map((k) => [k, pede[k]]));
        let saida;
        try {
          saida = callTool(f.nome, argumentos, { store: loja, now: new Date() }).texto;
        } catch (err) {
          saida = err.message;
        }
        // a busca repete a palavra procurada: o que não pode vir é a rede
        assert.equal(/Casa Aurora|WIFI:T/.test(saida), false, f.nome);
      }
    const d = s.data, bloco = s.block(MERCADO);
    limpo(toCSV(d).toString(), "CSV");
    limpo(toMarkdown(d, bloco, d.periods), "o .md do bloco");
    limpo(reportHtml(anotacoes(d, {})), "Relatório");
    limpo(trechos(d, { person: "Ana" }), "o Agora dos outros apps");
    limpo(blocosDaCasa(d, {}), "os blocos para os outros apps");
    limpo(markdownDoBloco(d, bloco), "Gemini Notebook");
    limpo(JSON.stringify(s.page(LISTA)), "a folha, de onde a busca e a Conversa leem");
  });

  it("nenhum arquivo além destes toca em data.wifi", () => {
    const raiz = new URL("../rootfs/app/", import.meta.url);
    const quem = fs.readdirSync(raiz).filter((f) => /\bwifi\b/i.test(fs.readFileSync(new URL(f, raiz), "utf8")));
    assert.deepEqual(quem.sort(), ["data/store.js", "reports/wifi-pdf.js", "routes/http.js", "routes/pages.js", "routes/report.js", "routes/session.js", "server.js", "services/privado.js", "services/wifi.js"]);
  });
});

describe("no servidor", () => {
  it("chega nas telas de quem vê a folha, imprime só para quem a vê, vai no backup e some com ela", async () => {
    const d = casa(Date.now());
    Object.assign(d.blocks.find((b) => b.id === IDEIAS), { so: "u-ana", owner: "Ana" });
    const c = await ligar({ ...d, app: { correria: true } });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const de = (tela, kind) => tela.avisos.filter((e) => e.kind === kind);
    const pega = (caminho, quem) => fetch(`${c.url}/${caminho}`, { headers: { "x-remote-user-id": quem } });

    assert.deepEqual(await ana("wifi/save", { page_id: LISTA, wifi: WIFI }), WIFI);
    await ate(() => de(beto, "wifi").length);
    assert.deepEqual(de(beto, "wifi")[0], { kind: "wifi", id: LISTA, wifi: WIFI });
    await ana("wifi/save", { page_id: FERIAS, wifi: { ...WIFI, oculta: true } });
    await assert.rejects(beto("wifi/save", { page_id: FERIAS, wifi: WIFI }));
    await assert.rejects(ana("wifi/save", { page_id: LISTA, wifi: { rede: "Visita", senha: "curta" } }), { code: "invalid_format", message: /pelo menos 8/ });
    await assert.rejects(ana("wifi/save", { page_id: "naoexiste01", wifi: WIFI }), { code: "gone" });
    await assert.rejects(ana("wifi/save", {}), { code: "gone" });
    assert.deepEqual((await ana("bootstrap")).data.wifi, { [LISTA]: WIFI, [FERIAS]: { ...WIFI, oculta: true } });
    assert.deepEqual((await beto("bootstrap")).data.wifi, { [LISTA]: WIFI });
    assert.equal(de(beto, "wifi").length, 1, "o da folha que é só da Ana não chega ao Beto");

    const pdf = await pega(`wifi.pdf?folha=${LISTA}`, "u-beto");
    assert.deepEqual([pdf.status, pdf.headers.get("content-type"), pdf.headers.get("cache-control"), pdf.headers.get("content-disposition")], [200, "application/pdf", "no-store", 'attachment; filename="wifi-da-visita.pdf"']);
    assert.equal(Buffer.from(await pdf.arrayBuffer()).subarray(0, 5).toString(), "%PDF-");
    for (const [caminho, quem] of [[`wifi.pdf?folha=${FERIAS}`, "u-beto"], ["wifi.pdf?folha=__proto__", "u-ana"], ["wifi.pdf", "u-ana"], ["wifi.pdf?folha=pg000000002", "u-ana"]]) {
      const r = await pega(caminho, quem);
      assert.deepEqual([r.status, await r.text()], [404, "Esta folha não tem Wi-Fi."], `${caminho} ${quem}`);
    }

    // a folha muda para um bloco que o Beto vê: o Wi-Fi dela chega também
    beto.avisos.length = 0;
    await ana("page/save", { page: { id: FERIAS, block: MERCADO } });
    await ate(() => de(beto, "wifi").length);
    assert.deepEqual([de(beto, "page")[0].page.id, de(beto, "wifi")[0].wifi.rede], [FERIAS, "Casa Aurora Visitas"]);

    // no Exportar e no backup, sim; nas ferramentas, no arquivo dos outros apps e no registro, não
    assert.deepEqual(JSON.parse(await (await pega("api/export/json", "u-ana")).text()).wifi[LISTA], WIFI);
    const feito = await ana("backups/create");
    const zip = fs.readFileSync(path.join(c.share, fs.readdirSync(c.share).find((f) => f.endsWith(".zip"))));
    assert.ok(feito && readZip(zip).some((f) => f.data.toString("utf8").includes("cafe-quente")));
    for (const f of fs.readdirSync(c.share).filter((x) => x.endsWith(".json"))) assert.equal(/cafe-quente|Casa Aurora/.test(fs.readFileSync(path.join(c.share, f), "utf8")), false, f);
    const { chave } = JSON.parse(fs.readFileSync(path.join(c.share, "correria.json"), "utf8"));
    for (const [nome, argumentos] of [["resumo", {}], ["ler_bloco", { bloco: "Mercado" }], ["ler_folha", { folha: LISTA }], ["agora", {}]]) {
      const r = await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome, argumentos }) });
      const t = await r.text();
      assert.deepEqual([r.status, /cafe-quente|Casa Aurora/.test(t)], [200, false], `${nome}: ${t.slice(0, 200)}`);
    }

    // tirar, e apagar a folha
    beto.avisos.length = 0;
    assert.equal(await ana("wifi/save", { page_id: FERIAS, wifi: null }), null);
    await ate(() => de(beto, "wifi").length);
    assert.equal(de(beto, "wifi")[0].wifi, null);
    await ana("page/delete", { page_id: LISTA });
    assert.deepEqual((await ana("bootstrap")).data.wifi, {});
    assert.equal(JSON.stringify(await ana("apagados/list")).includes("cafe-quente"), false);
    await c.para();
  });
});

describe("a tela", () => {
  globalThis.matchMedia ??= () => ({ matches: false });
  /** A tela de mentira com a folha f1 (o que o memoria-app.js faz, em volta da mixin). */
  const abrir = (o = {}) => {
    class Base {
      _leave(p) {
        this.saiu = p;
      }
    }
    const t = Object.assign(new (WifiMixin(Base))(), {
      wifi: {}, avisos: [], pedidos: [], _senhaVista: "", _guarda: 0, _falta: "",
      _page: (id) => (id === "f1" ? { id, text: "" } : undefined),
      _wifiDa: (id) => t.wifi[id],
      _poeWifi(id, w) { if (w) t.wifi[id] = w; else delete t.wifi[id]; },
      _openSheet(s, f) { t._sheet = s; t._form = f; t._guarda++; },
      _closeSheet() { t._sheet = null; t._guarda++; },
      _setForm(f) { t._form = { ...t._form, ...f }; },
      _recusar(campo) { t._falta = campo; },
      _cursorNo(q) { t.cursor = q; },
      _showToast(texto, acao) { t.avisos.push(acao ? `${texto} [${acao.label}]` : texto); t.acao = acao; },
      _flushSave: async (id) => t.pedidos.push(["folha", id]),
      _haptic() {}, _fullOn: () => false, _sheetHead: (nome) => html`<h3>${nome}</h3>`,
      api: { saveWifi: async (id, w) => (t.pedidos.push([id, w]), wifiDe(w)), wifiPdfUrl: (id) => `http://casa.exemplo/wifi.pdf?folha=${id}` },
      ...o,
    });
    return t;
  };

  it("o cartão: o QR Code, a rede, a senha escondida até tocar e o Imprimir", () => {
    const t = abrir();
    assert.equal(t._cartaoWifi("f1"), nothing);
    t.wifi.f1 = WIFI;
    assert.equal(text(t._cartaoWifi("f1")), "Casa Aurora Visitas •••••••• Mostrar a senha Imprimir");
    const h = render(t._cartaoWifi("f1")).html;
    const lado = matriz(TEXTO).length + 8;
    assert.ok(h.includes(`viewBox="0 0 ${lado} ${lado}"`) && h.includes('fill="#fff"') && h.includes('aria-label="QR Code do Wi-Fi Casa Aurora Visitas"'), "o fundo branco e a margem de 4");
    assert.equal(h.includes("cafe-quente"), false, "nem no meio do HTML");
    // o desenho, de volta aos quadradinhos
    const m = matriz(TEXTO), lido = m.map((l) => l.map(() => false));
    for (const [, x, y, l] of h.matchAll(/M(\d+) (\d+)h(\d+)v1h-\3z/g)) for (let k = 0; k < +l; k++) lido[y - MARGEM][x - MARGEM + k] = true;
    assert.deepEqual(lido, m.map((l) => [...l].map(Boolean)));
    click(t._cartaoWifi("f1"), "Mostrar a senha");
    assert.equal(text(t._cartaoWifi("f1")), "Casa Aurora Visitas cafe-quente Esconder a senha Imprimir");
    click(t._cartaoWifi("f1"), "Esconder a senha");
    assert.equal(t._senhaVista, "");
    t._senhaVista = "f1";
    t._leave({ page: "f1" });
    assert.deepEqual([t._senhaVista, t.saiu], ["", { page: "f1" }], "ao sair da folha, escondida de novo");
    t.wifi.f1 = { rede: "Visita" };
    assert.equal(text(t._cartaoWifi("f1", false)), "Visita Sem senha Imprimir");
    t._fullOn = () => true;
    assert.equal(text(t._cartaoWifi("f1")), "Visita Sem senha", "na Tela cheia, sem o Imprimir");
  });

  it("os toques no cartão não abrem a folha para escrever", () => {
    const t = abrir();
    t.wifi.f1 = WIFI;
    const cartao = controls(t._cartaoWifi("f1"))[0];
    let parou = 0;
    const e = (key) => ({ key, stopPropagation: () => parou++ });
    cartao.on.click(e());
    for (const k of ["Enter", " ", "ArrowRight"]) cartao.on.keydown(e(k));
    assert.equal(parou, 3);
  });

  it("o Imprimir baixa o PDF; na prévia, avisa", () => {
    const t = abrir();
    t.wifi.f1 = WIFI;
    assert.match(render(t._cartaoWifi("f1")).html, /href="http:\/\/casa\.exemplo\/wifi\.pdf\?folha=f1"/);
    const baixar = { preventDefault() {}, currentTarget: { href: "http://casa.exemplo/wifi.pdf", download: "wifi-da-visita.pdf" }, target: {} };
    globalThis.top ??= globalThis;
    click(t._cartaoWifi("f1"), "Imprimir", baixar);
    const previa = abrir({ api: {} });
    previa.wifi.f1 = WIFI;
    let segurou = 0;
    click(previa._cartaoWifi("f1"), "Imprimir", { preventDefault: () => segurou++ });
    assert.deepEqual([previa.avisos, segurou], [["Na prévia o PDF não é baixado."], 1]);
  });

  it("a janela: põe, com os avisos do que falta em cada campo", async () => {
    const t = abrir();
    t._openWifi("f1");
    assert.deepEqual([t._sheet, t._form.tem, t.cursor], ["wifi", false, undefined], "no celular nada abre o teclado sozinho");
    const v = () => t._renderWifi();
    assert.match(text(v()), /^Wi-Fi da visita Nome da rede Segurança Com senha Sem senha Senha Opções Rede escondida .* Quem vê o desenho entra na rede\. Prefira a rede de visitas do roteador\. Adicionar$/);
    await t._salvaWifi();
    assert.match(render(v()).html, /role="alert">Escreva o nome da rede\.</);
    const campo = (nome) => controls(v()).find((c) => c.attrs.includes(`data-obrigatorio="${nome}"`));
    campo("rede").on.input({ target: { value: "Casa Aurora Visitas" } });
    assert.equal(render(v()).html.includes("alert"), false, "escreveu: o aviso sai");
    campo("rede").on.keydown({ key: "Enter" });
    await null;
    assert.match(render(v()).html, /role="alert">Escreva a senha ou escolha Sem senha\.</);
    campo("senha").on.input({ target: { value: "cafe-quente" } });
    assert.match(render(v()).html, /id="wf-senha" type="?password/);
    click(v(), "Mostrar a senha");
    assert.match(render(v()).html, /id="wf-senha" type="?text/);
    fire(v(), "Rede escondida", "change", { target: { checked: true } });
    await t._salvaWifi();
    assert.deepEqual([t.pedidos, t.avisos, t._sheet], [[["folha", "f1"], ["f1", { ...WIFI, oculta: true }]], ["Wi-Fi na folha"], null]);
    assert.deepEqual(t.wifi.f1, { ...WIFI, oculta: true });
  });

  it("no computador, o cursor vai para o nome da rede; mudando, não", () => {
    const antes = globalThis.matchMedia;
    globalThis.matchMedia = () => ({ matches: true });
    try {
      const t = abrir();
      t._openWifi("f1");
      assert.equal(t.cursor, '.sheet input[data-obrigatorio="rede"]');
      const outra = abrir();
      outra.wifi.f1 = WIFI;
      outra._openWifi("f1");
      assert.equal(outra.cursor, undefined);
    } finally {
      globalThis.matchMedia = antes;
    }
  });

  it("muda para sem senha e salva; a senha de antes não fica", async () => {
    const t = abrir();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    assert.deepEqual([t._form.tem, t._form.senha, t._form.aberta], [true, "cafe-quente", false]);
    click(t._renderWifi(), "Sem senha");
    assert.equal(render(t._renderWifi()).html.includes("wf-senha"), false);
    click(t._renderWifi(), "Salvar");
    await ate(() => t.avisos.length);
    assert.deepEqual([t.avisos, t.wifi.f1], [["Wi-Fi salvo"], { rede: "Casa Aurora Visitas" }]);
  });

  it("não salva duas vezes; o que falha é dito e a janela fica; a que foi fechada no meio não volta", async () => {
    const t = abrir();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    t._form.busy = true;
    await t._salvaWifi();
    assert.deepEqual(t.pedidos, []);
    t._form.busy = false;
    t.api.saveWifi = async () => {
      throw new Error("Sem conexão com o MemorIA");
    };
    await t._salvaWifi();
    assert.deepEqual([t.avisos, t._sheet, t._form.busy], [["Não consegui salvar: Sem conexão com o MemorIA"], "wifi", false]);
    const lento = abrir();
    let solta;
    lento.api.saveWifi = () => new Promise((ok) => (solta = () => ok(WIFI)));
    lento._openWifi("f1");
    Object.assign(lento._form, WIFI);
    const salvando = lento._salvaWifi();
    await ate(() => solta);
    lento._closeSheet();
    solta();
    await salvando;
    assert.deepEqual([lento.avisos, lento.wifi.f1], [[], WIFI], "salvou, sem fechar outra janela nem avisar por cima");
    lento._openWifi("f1");
    lento.api.saveWifi = () => new Promise((_, nao) => (solta = () => nao(new Error("caiu"))));
    solta = null;
    const outra = lento._salvaWifi();
    await ate(() => solta);
    lento._closeSheet();
    solta();
    await outra;
    assert.deepEqual([lento.avisos, lento._form.busy], [["Não consegui salvar: caiu"], true]);
  });

  it("Tirar, com o Desfazer", async () => {
    const t = abrir();
    t.wifi.f1 = WIFI;
    t._openWifi("f1");
    click(t._renderWifi(), "Tirar o Wi-Fi da folha");
    await ate(() => t.avisos.length);
    assert.deepEqual([t.avisos, t.wifi, t._sheet], [["Wi-Fi tirado da folha [Desfazer]"], {}, null]);
    await t.acao.run();
    assert.deepEqual([t.avisos.at(-1), t.wifi], ["Wi-Fi de volta na folha", { f1: WIFI }]);
    t.api.saveWifi = async () => {
      throw new Error("caiu");
    };
    t._openWifi("f1");
    await t._tiraWifi();
    assert.deepEqual([t.avisos.at(-1), t.wifi], ["Não consegui tirar: caiu", { f1: WIFI }]);
    await t._voltaWifi({ f1: WIFI });
    assert.equal(t.avisos.at(-1), "O Wi-Fi não voltou: caiu");
    delete t.wifi.f1;
    const antes = t.avisos.length;
    await t._tiraWifi();
    assert.equal(t.avisos.length, antes, "já tinha saído em outro aparelho");
  });

  it("as confirmações de apagar dizem que a senha não fica em Apagados", () => {
    const app = fs.readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8");
    assert.equal(SENHA_SAI, "A senha do Wi-Fi não fica em Apagados.");
    assert.ok((app.match(/SENHA_SAI/g) || []).length >= 3, "na folha e no bloco");
  });
});
