// Configurações › Dados (shared/lit/data-panel.js e a tela de Dados de cada app): o que cada pessoa vê na aba, o Criar backup, e as janelas dos
// backups, das versões e dos apagados: enquanto carregam, vazias, com a lista e sem resposta. O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels, noSite } from "./_lit.mjs";
import { com } from "./_screen.mjs";
import { APP_NOME } from "./_source.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { DadosAvisoMixin } = await import("../frontend/src/shared/data-notice.js");
const [arquivo, mixin] = { resolvia: ["data-panel", "DataMixin"], cronologia: ["settings/data-panel", "DataMixin"], memoria: ["data", "DataScreen"] }[APP_NOME];
const Dados = (await import(`../frontend/src/screens/${arquivo}.js`))[mixin];
const mais = APP_NOME === "cronologia" ? [(await import("../frontend/src/screens/settings/deleted.js")).ApagadosMixin] : [];

const EM = new Date(2026, 10, 20, 9, 5).getTime();
const QUANDO = "20/11/2026 às 09:05";
/** Um apagado, como o servidor de cada app o guarda. */
const APAGADO = {
  resolvia: { id: "a1", lista: "todo.casa", nome: "Casa", item: { summary: "Trocar a lâmpada" }, tinha: {}, em: EM },
  cronologia: { id: "a1", tipo: "evento", summary: "Trocar a lâmpada", start: "2026-12-01T10:00:00", em: EM },
  memoria: { id: "a1", tipo: "folha", nome: "Trocar a lâmpada", bloco: "Casa", em: EM },
}[APP_NOME];

class Aba extends com(DadosAvisoMixin, Dados, ...mais) {
  constructor(respostas, { pode = true, endereco = (f) => `https://casa.exemplo/dados.${f}` } = {}) {
    super(respostas);
    // o endereço de cada arquivo, no nome que cada app usa
    const arquivos = endereco && { url: endereco, dataUrl: endereco, exportUrl: endereco };
    if (arquivos) {
      const api = this.api;
      this.api = new Proxy(api, { get: (_, n) => arquivos[n] || api[n] });
      if (this.hass.resolvia) this.hass.resolvia = { data: this.api };
    } else this.api = new Proxy(this.api, { get: (a, n) => (n === "exportUrl" ? () => "" : a[n]) });
    this.pode = pode;
    this.foi = [];
    this._confirmRestoreBackup = (b) => this.foi.push(["restaurar", b.name]);
    this._confirmRestoreVersion = (v) => this.foi.push(["restaurar", v.name]);
    this._confirmErase = () => this.foi.push(["apagar tudo"]);
  }
  _administra() {
    return this.pode;
  }
  // de outros arquivos da tela
  _list() {
    return { name: "Casa", features: 127 };
  }
  _icSalva() {
    return "";
  }
  _cartaoCopias() {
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
    const t = new Aba({});
    const titulos = [...render(t._renderDataPanel()).html.matchAll(/<h2>([^<]*)</g)].map((m) => m[1]);
    assert.deepEqual(titulos, ["Exportar", "Backup na pasta share", "Apagados", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"]);
    click(t._renderDataPanel(), "Apagar tudo");
    assert.deepEqual(t.foi, [["apagar tudo"]]);
  });

  it("quem não administra, só o que não muda a casa: exportar, criar um backup, os apagados e onde ficam", () => {
    const t = new Aba({}, { pode: false });
    const titulos = [...render(t._renderDataPanel()).html.matchAll(/<h2>([^<]*)</g)].map((m) => m[1]);
    assert.deepEqual(titulos, ["Exportar", "Backup na pasta share", "Apagados", "Onde ficam os dados"]);
    assert.doesNotMatch(t.aba, /Baixar banco|Ver backups/);
  });

  it("cada arquivo com o endereço dele; na prévia, sem arquivo, o porquê", () => {
    const t = new Aba({});
    const { html } = render(t._renderDataPanel());
    for (const f of ["csv", "json", "zip", "banco"]) assert.ok(html.includes(`href="https://casa.exemplo/dados.${f}"`), f);
    let parou = 0;
    click(t._renderDataPanel(), "Baixar ZIP", { preventDefault: () => parou++ });
    assert.equal(parou, 0, "o navegador baixa");
    const previa = new Aba({}, { endereco: null });
    if (APP_NOME === "resolvia") previa.hass.resolvia = { data: { url: () => "" } };
    click(previa._renderDataPanel(), "Baixar ZIP", { preventDefault: () => parou++ });
    assert.deepEqual([parou, previa.toasts], [1, ["Na prévia os arquivos não são baixados."]]);
  });

  it("os dados que não abriram: o Exportar e o Criar backup desligados, para não guardar uma casa vazia", () => {
    const t = new Aba({});
    t._dados = { nao_abriu: "2026-11-20T09:05:00" };
    const { html } = render(t._renderDataPanel());
    assert.match(html, /<button class="btn outline sm" disabled>(?:(?!<\/button>).)*Baixar ZIP/s);
    assert.match(html, /class="btn primary sm" disabled/);
    assert.doesNotMatch(html, /href="https:\/\/casa\.exemplo/);
  });

  it("onde ficam os dados: dentro do Home Assistant, os backups dele; no site, a pasta no computador", async () => {
    const t = new Aba({ backups: { available: false } });
    assert.match(t.aba, /Onde ficam os dados .*Os backups do Home Assistant guardam/);
    const volta = noSite({ base: "site" });
    try {
      assert.match(t.aba, new RegExp(`Onde ficam os dados No computador do site, na pasta dados/${APP.chave}\\.`));
      await t._loadBackups();
      assert.match(t.aba, /Confira se há espaço livre no computador do site\./);
    } finally {
      volta();
    }
  });

  it("o backup sozinho: desligar e ligar guardam; sem espaço no disco, avisa que parou", async () => {
    const t = new Aba({});
    t._backups = { sem_espaco: true, backups: [] };
    assert.match(t.aba, /O backup sozinho está parado: há menos de 2 GB livres/);
    await fire(t._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: false } });
    assert.doesNotMatch(t.aba, /está parado/, "desligado, não há o que avisar");
    await fire(t._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: true } });
    assert.deepEqual(t.prefs, [{ backup_auto: false }, { backup_auto: null }]);
  });

  it("Escolher arquivo abre a escolha, vazia, para o mesmo arquivo valer de novo", () => {
    const t = new Aba({});
    t._pickDataImport();
    const campo = { value: "velho", click: () => t.foi.push(["abriu", campo.value]) };
    t.campos[`#${APP.prefixo}-data-import`] = t.campos["#mm-import"] = campo;
    click(t._renderDataPanel(), /^Escolher arquivos?$/);
    assert.deepEqual(t.foi, [["abriu", ""]]);
  });
});

describe("Criar backup", () => {
  it("diz que está criando, depois que criou, e a lista vem de novo", async () => {
    let solta;
    const t = new Aba({ createBackup: () => new Promise((ok) => (solta = ok)), backups: { backups: [] } });
    const vai = click(t._renderDataPanel(), "Criar backup");
    assert.match(t.aba, /Criando…/);
    assert.match(render(t._renderDataPanel()).html, /class="btn primary sm" disabled/);
    solta({});
    await vai;
    assert.deepEqual([t.toasts, t.haptics], [["Backup criado"], ["success"]]);
    assert.deepEqual(t.pedidos.map(([n]) => n), ["createBackup", "backups"]);
    assert.doesNotMatch(t.aba, /Criando…/);
  });

  it("não deu: o porquê, e dá para tentar de novo", async () => {
    const t = new Aba({ createBackup: new Error("O disco está cheio.") });
    await t._createBackup();
    assert.match(t.toasts[0], /^Não consegui criar o backup\. O disco está cheio\./);
    assert.doesNotMatch(t.aba, /Criando…/);
  });

  it("a pasta que não deixa gravar: o botão desligado e o porquê, na aba e na janela", async () => {
    const t = new Aba({ backups: { available: false } });
    await t._openBackups();
    assert.match(render(t._renderDataPanel()).html, /class="btn primary sm" disabled/);
    assert.match(t.aba, /Confira se há espaço livre/);
    assert.match(text(t._renderBackups()), /^Backups O \S+ não consegue gravar/);
  });
});

/** Uma janela com uma lista: carregando, vazia, sem resposta (com o Tentar de novo) e com a lista. */
function janela({ nome, abrir, desenho, pedido, vazia, item, linha, acao = "Restaurar", botao = /^Restaurar$/ }) {
  describe(`a janela ${nome}`, () => {
    const lista = (r) => (pedido === "backups" ? { backups: r } : r);
    it("carregando; vazia, a frase; com a lista, cada um com o botão dele", async () => {
      const t = new Aba({ [pedido]: lista([]) });
      const vai = t[abrir]();
      assert.match(text(t[desenho]()), new RegExp(`^${nome} Carregando…$`));
      await vai;
      assert.match(text(t[desenho]()), vazia);
      const c = new Aba({ [pedido]: lista([item]) });
      await c[abrir]();
      assert.match(text(c[desenho]()), linha);
      if (acao) {
        click(c[desenho](), botao);
        assert.deepEqual(c.foi, [["restaurar", item.name]]);
      }
    });

    it("sem resposta: a frase e o Tentar de novo, que carrega", async () => {
      const respostas = { [pedido]: new Error("502") };
      const t = new Aba(respostas);
      await t[abrir]();
      assert.match(text(t[desenho]()), new RegExp(`^${nome} O ${APP.nome} não respondeu\\. Tentar de novo$`));
      respostas[pedido] = lista([item]);
      const vai = click(t[desenho](), "Tentar de novo");
      assert.match(text(t[desenho]()), /Carregando…$/);
      await vai;
      assert.match(text(t[desenho]()), linha);
      respostas[pedido] = new TypeError("Failed to fetch");
      await t[abrir]();
      assert.match(text(t[desenho]()), /Sem conexão com o Home Assistant\. Tentar de novo$/);
    });

    it("fechada no meio, o que chega depois não mexe em outra janela", async () => {
      const respostas = { [pedido]: lista([item]) };
      const t = new Aba(respostas);
      for (const r of [respostas[pedido], new Error("x")]) {
        respostas[pedido] = r;
        const vai = t[abrir]();
        t._openSheet("outra", { tudo: "igual" });
        await vai;
        assert.deepEqual(t._form, { tudo: "igual" });
      }
    });
  });
}
janela({
  nome: "Backups",
  abrir: "_openBackups",
  desenho: "_renderBackups",
  pedido: "backups",
  vazia: /Nenhum backup/,
  item: { name: "casa.zip", date: EM, size: 3 * 1048576 },
  linha: new RegExp(`${QUANDO} 3,0 MB · casa\\.zip Restaurar$`),
});
janela({
  nome: "Versões anteriores",
  abrir: "_openVersions",
  desenho: "_renderVersions",
  pedido: "versions",
  vazia: /Nenhuma versão anterior\. A primeira aparece depois que você mudar alguma coisa\.$/,
  item: { name: "v1.json", when: EM, reason: "antes-de-importar", items: 3, lists: 0, rules: 0, calendars: 2, points: 1, blocks: 2, pages: 3 },
  linha: new RegExp(`${QUANDO} .*antes de importar Restaurar$`),
});
janela({
  nome: "Apagados",
  abrir: "_openApagados",
  desenho: "_renderApagados",
  pedido: "apagados",
  vazia: /Nada apagado nos últimos 30 dias\.$/,
  item: APAGADO,
  linha: /Trocar a lâmpada .*20\/11\/2026.* Trazer de volta$/,
  acao: "",
});

it("os dez backups mais novos, e o tamanho dos pequenos em KB", async () => {
  const t = new Aba({ backups: { backups: Array.from({ length: 12 }, (_, i) => ({ name: `b${i}.zip`, date: EM, size: i ? 2048 : 10 })) } });
  await t._openBackups();
  assert.equal(labels(t._renderBackups()).filter((l) => l === "Restaurar").length, 10);
  assert.match(text(t._renderBackups()), /1 KB · b0\.zip.*2 KB · b1\.zip/);
});

it("num servidor que ainda não faz backup, nada é pedido", async () => {
  const t = new Aba({}, { endereco: null });
  if (APP_NOME === "resolvia") t.hass.resolvia = { data: {} };
  await t._loadBackups();
  assert.deepEqual(t.pedidos, []);
});
