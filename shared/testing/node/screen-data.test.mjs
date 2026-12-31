// Configurações › Dados (shared/lit/data-panel.js e a tela de Dados de cada app): o que cada pessoa vê na aba, o Criar backup, e as janelas dos
// backups, das versões e dos apagados: enquanto carregam, vazias, com a lista e sem resposta. O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels, noSite } from "./_lit.mjs";
import { with_ } from "./_screen.mjs";
import { APP_NAME } from "./_source.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { NoticeDataMixin } = await import("../frontend/src/shared/data-notice.js");
const [file, mixin] = { resolvia: ["data-panel", "DataMixin"], cronologia: ["settings/data-panel", "DataMixin"], memoria: ["data", "DataScreen"] }[APP_NAME];
const Data = (await import(`../frontend/src/screens/${file}.js`))[mixin];
const more = APP_NAME === "cronologia" ? [(await import("../frontend/src/screens/settings/deleted.js")).DeletedMixin] : [];

const AT = new Date(2026, 10, 20, 9, 5).getTime();
const WHEN = "20/11/2026 às 09:05";
/** Um apagado, como o servidor de cada app o guarda. */
const DELETED = {
  resolvia: { id: "a1", lista: "todo.casa", nome: "Casa", item: { summary: "Trocar a lâmpada" }, tinha: {}, em: AT },
  cronologia: { id: "a1", tipo: "evento", summary: "Trocar a lâmpada", start: "2026-12-01T10:00:00", em: AT },
  memoria: { id: "a1", tipo: "folha", nome: "Trocar a lâmpada", bloco: "Casa", em: AT },
}[APP_NAME];

class Tab extends with_(NoticeDataMixin, Data, ...more) {
  constructor(responses, { pode: can = true, endereco: address = (f) => `https://casa.exemplo/dados.${f}` } = {}) {
    super(responses);
    // o endereço de cada arquivo, no nome que cada app usa
    const files = address && { url: address, dataUrl: address, exportUrl: address };
    if (files) {
      const api = this.api;
      this.api = new Proxy(api, { get: (_, n) => files[n] || api[n] });
      if (this.hass.resolvia) this.hass.resolvia = { data: this.api };
    } else this.api = new Proxy(this.api, { get: (a, n) => (n === "exportUrl" ? () => "" : a[n]) });
    this.pode = can;
    this.foi = [];
    this._confirmRestoreBackup = (b) => this.foi.push(["restaurar", b.name]);
    this._confirmRestoreVersion = (v) => this.foi.push(["restaurar", v.name]);
    this._confirmErase = () => this.foi.push(["apagar tudo"]);
  }
  _manages() {
    return this.pode;
  }
  // de outros arquivos da tela
  _list() {
    return { name: "Casa", features: 127 };
  }
  _icSave() {
    return "";
  }
  _copiesCard() {
    return "";
  }
  _writable() {
    return [];
  }
  get aba() {
    return text(this._renderDataPanel());
  }
}

describe("a aba", () => {
  it("quem administra vê tudo, na ordem da família", () => {
    const t = new Tab({});
    const titleList = [...render(t._renderDataPanel()).html.matchAll(/<h2>([^<]*)</g)].map((m) => m[1]);
    assert.deepEqual(titleList, ["Exportar", "Backup na pasta share", "Apagados", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"]);
    click(t._renderDataPanel(), "Apagar tudo");
    assert.deepEqual(t.foi, [["apagar tudo"]]);
  });

  it("quem não administra, só o que não muda a casa: exportar, criar um backup, os apagados e onde ficam", () => {
    const t = new Tab({}, { pode: false });
    const titleList = [...render(t._renderDataPanel()).html.matchAll(/<h2>([^<]*)</g)].map((m) => m[1]);
    assert.deepEqual(titleList, ["Exportar", "Backup na pasta share", "Apagados", "Onde ficam os dados"]);
    assert.doesNotMatch(t.aba, /Baixar banco de dados|Ver backups/);
  });

  it("cada arquivo com o endereço dele; na prévia, sem arquivo, o porquê", () => {
    const t = new Tab({});
    const { html } = render(t._renderDataPanel());
    for (const f of ["csv", "json", "zip", "banco"]) assert.ok(html.includes(`href="https://casa.exemplo/dados.${f}"`), f);
    let hasStopped = 0;
    click(t._renderDataPanel(), "Baixar ZIP", { preventDefault: () => hasStopped++ });
    assert.equal(hasStopped, 0, "o navegador baixa");
    const previewData = new Tab({}, { endereco: null });
    if (APP_NAME === "resolvia") previewData.hass.resolvia = { data: { url: () => "" } };
    click(previewData._renderDataPanel(), "Baixar ZIP", { preventDefault: () => hasStopped++ });
    assert.deepEqual([hasStopped, previewData.toasts], [1, ["Na prévia os arquivos não são baixados."]]);
  });

  it("os dados que não abriram: o Exportar e o Criar backup desligados, para não guardar uma casa vazia", () => {
    const t = new Tab({});
    t._dados = { nao_abriu: "2026-11-20T09:05:00" };
    const { html } = render(t._renderDataPanel());
    assert.match(html, /<button class="btn outline sm" disabled>(?:(?!<\/button>).)*Baixar ZIP/s);
    assert.match(html, /class="btn primary sm" disabled/);
    assert.doesNotMatch(html, /href="https:\/\/casa\.exemplo/);
  });

  it("onde ficam os dados: dentro do Home Assistant, os backups dele; no site, a pasta no computador", async () => {
    const t = new Tab({ backups: { available: false } });
    assert.match(t.aba, /Onde ficam os dados .*Os backups do Home Assistant guardam/);
    const back = noSite({ base: "site" });
    try {
      assert.match(t.aba, new RegExp(`Onde ficam os dados No computador do site, na pasta dados/${APP.chave}\\.`));
      await t._loadBackups();
      assert.match(t.aba, /Confira se há espaço livre no computador do site\./);
    } finally {
      back();
    }
  });

  it("o backup sozinho: desligar e ligar guardam; sem espaço no disco, avisa que parou", async () => {
    const t = new Tab({});
    t._backups = { sem_espaco: true, backups: [] };
    assert.match(t.aba, /O backup sozinho está parado: falta espaço livre/);
    await fire(t._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: false } });
    assert.doesNotMatch(t.aba, /está parado/, "desligado, não há o que avisar");
    await fire(t._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: true } });
    assert.deepEqual(t.prefs, [{ backup_auto: false }, { backup_auto: null }]);
  });

  it("quantas cópias guardar, de quanto em quanto tempo e quanto deixar livre: os botões e o Outro", async () => {
    const t = new Tab({});
    t.requestUpdate = () => {};
    assert.doesNotMatch(t.aba, /Quantos backups/, "o Mais opções começa fechado");
    const more = () => labels(t._renderDataPanel()).filter((x) => x === "Mais opções").length;
    assert.equal(more(), 4, "o backup, os apagados, as versões e onde ficam os dados");
    t._copyNumbers.open("backup", "versions");
    assert.match(t.aba, /Um por semana\. Mais opções Criar a cada .* Quantos backups guardar .* Todos Outro Parar quando sobrar menos de 500 MB 1 GB/);
    await click(t._renderDataPanel(), "15 dias");
    await click(t._renderDataPanel(), "Todos");
    await click(t._copyNumbers.field("versoes_guardar", { start: 3, ready: [3], low: 1, high: 1000, unit: ["versão", "versões"], title: "Quantas versões guardar", icon: "archive" }), "Outro");
    await fire(t._renderDataPanel(), "Quantas versões guardar: outro número", "change", { target: { value: "1001" } });
    assert.match(t.aba, /De 1 a 1000 versões\./);
    await fire(t._renderDataPanel(), "Quantas versões guardar: outro número", "change", { target: { value: "2" } });
    assert.deepEqual(t.prefs, [{ backup_dias: 15 }, { backup_guardar: 0 }, { versoes_guardar: 2 }]);
    t._copyNumbers.open("deleted", "where");
    assert.match(t.aba, /ficam? aqui por 30 dias\..* Guardar os apagados por 30 dias 90 dias 1 ano Sempre Outro .* Guardar o histórico por 400 dias 2 anos 5 anos Sempre Outro (?:Tamanho das fotos novas Menor Normal Maior Outro )?Guardar o Uso da IA por/);
    await click(t._renderDataPanel(), "2 anos");
    assert.deepEqual(t.prefs.at(-1), { historico_dias: 730 });
    await fire(t._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: false } });
    assert.doesNotMatch(t.aba, /Criar a cada|Parar quando/, "com ele desligado, só o quantos guardar");
  });

  it("Escolher arquivo abre a escolha, vazia, para o mesmo arquivo valer de novo", () => {
    const t = new Tab({});
    t._pickDataImport();
    const field = { value: "velho", click: () => t.foi.push(["abriu", field.value]) };
    t.campos[`#${APP.prefixo}-data-import`] = t.campos["#mm-import"] = field;
    click(t._renderDataPanel(), /^Escolher arquivos?$/);
    assert.deepEqual(t.foi, [["abriu", ""]]);
  });
});

describe("Criar backup", () => {
  it("diz que está criando, depois que criou, e a lista vem de novo", async () => {
    let release;
    const t = new Tab({ createBackup: () => new Promise((ok) => (release = ok)), backups: { backups: [] } });
    const goes = click(t._renderDataPanel(), "Criar backup");
    assert.match(t.aba, /Criando…/);
    assert.match(render(t._renderDataPanel()).html, /class="btn primary sm" disabled/);
    release({});
    await goes;
    assert.deepEqual([t.toasts, t.haptics], [["Backup criado"], ["success"]]);
    assert.deepEqual(t.pedidos.map(([n]) => n), ["createBackup", "backups"]);
    assert.doesNotMatch(t.aba, /Criando…/);
  });

  it("não deu: o porquê, e dá para tentar de novo", async () => {
    const t = new Tab({ createBackup: new Error("O disco está cheio.") });
    await t._createBackup();
    assert.match(t.toasts[0], /^Não consegui criar o backup\. O disco está cheio\./);
    assert.doesNotMatch(t.aba, /Criando…/);
  });

  it("a pasta que não deixa gravar: o botão desligado e o porquê, na aba e na janela", async () => {
    const t = new Tab({ backups: { available: false } });
    await t._openBackups();
    assert.match(render(t._renderDataPanel()).html, /class="btn primary sm" disabled/);
    assert.match(t.aba, /Confira se há espaço livre/);
    assert.match(text(t._renderBackups()), /^Backups O \S+ não consegue gravar/);
  });
});

/** Uma janela com uma lista: carregando, vazia, sem resposta (com o Tentar de novo) e com a lista. */
function dialog({ nome: name, abrir: open, desenho: drawing, pedido: request, vazia: blank, item, linha: row, acao: action = "Restaurar", botao: button = /^Restaurar$/ }) {
  describe(`a janela ${name}`, () => {
    const itemList = (r) => (request === "backups" ? { backups: r } : r);
    it("carregando; vazia, a frase; com a lista, cada um com o botão dele", async () => {
      const t = new Tab({ [request]: itemList([]) });
      const goes = t[open]();
      assert.match(text(t[drawing]()), new RegExp(`^${name} Carregando…$`));
      await goes;
      assert.match(text(t[drawing]()), blank);
      const c = new Tab({ [request]: itemList([item]) });
      await c[open]();
      assert.match(text(c[drawing]()), row);
      if (action) {
        click(c[drawing](), button);
        assert.deepEqual(c.foi, [["restaurar", item.name]]);
      }
    });

    it("sem resposta: a frase e o Tentar de novo, que carrega", async () => {
      const responses = { [request]: new Error("502") };
      const t = new Tab(responses);
      await t[open]();
      assert.match(text(t[drawing]()), new RegExp(`^${name} O ${APP.nome} não respondeu\\. Tentar de novo$`));
      responses[request] = itemList([item]);
      const goes = click(t[drawing](), "Tentar de novo");
      assert.match(text(t[drawing]()), /Carregando…$/);
      await goes;
      assert.match(text(t[drawing]()), row);
      responses[request] = new TypeError("Failed to fetch");
      await t[open]();
      assert.match(text(t[drawing]()), /Sem conexão com o Home Assistant\. Tentar de novo$/);
    });

    it("fechada no meio, o que chega depois não mexe em outra janela", async () => {
      const responses = { [request]: itemList([item]) };
      const t = new Tab(responses);
      for (const r of [responses[request], new Error("x")]) {
        responses[request] = r;
        const goes = t[open]();
        t._openSheet("outra", { tudo: "igual" });
        await goes;
        assert.deepEqual(t._form, { tudo: "igual" });
      }
    });
  });
}
dialog({
  nome: "Backups",
  abrir: "_openBackups",
  desenho: "_renderBackups",
  pedido: "backups",
  vazia: /Nenhum backup/,
  item: { name: "casa.zip", date: AT, size: 3 * 1048576 },
  linha: new RegExp(`${WHEN} 3,0 MB · casa\\.zip Restaurar$`),
});
dialog({
  nome: "Versões anteriores",
  abrir: "_openVersions",
  desenho: "_renderVersions",
  pedido: "versions",
  vazia: /Nenhuma versão anterior\. A primeira aparece depois que você mudar alguma coisa\.$/,
  item: { name: "v1.json", when: AT, reason: "antes-de-importar", items: 3, lists: 0, rules: 0, calendars: 2, points: 1, blocks: 2, pages: 3 },
  linha: new RegExp(`${WHEN} .*antes de importar Restaurar$`),
});
dialog({
  nome: "Apagados",
  abrir: "_openDeleted",
  desenho: "_renderDeleted",
  pedido: "apagados",
  vazia: /Nada apagado\.$/,
  item: DELETED,
  linha: /Trocar a lâmpada .*20\/11\/2026.* Trazer de volta$/,
  acao: "",
});

it("todos os backups que a casa guarda (podem ser mais de dez), e o tamanho dos pequenos em KB", async () => {
  const t = new Tab({ backups: { backups: Array.from({ length: 12 }, (_, i) => ({ name: `b${i}.zip`, date: AT, size: i ? 2048 : 10 })) } });
  await t._openBackups();
  assert.equal(labels(t._renderBackups()).filter((l) => l === "Restaurar").length, 12);
  assert.match(text(t._renderBackups()), /1 KB · b0\.zip.*2 KB · b1\.zip/);
});

it("num servidor que ainda não faz backup, nada é pedido", async () => {
  const t = new Tab({}, { endereco: null });
  if (APP_NAME === "resolvia") t.hass.resolvia = { data: {} };
  await t._loadBackups();
  assert.deepEqual(t.pedidos, []);
});
