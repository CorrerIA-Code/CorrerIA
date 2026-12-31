// tests/ui: CronologIA: a cor de cada pessoa e pet (a do índice, que o servidor dá: a escolhida em Mais › Família, a do calendário ou a livre) no
// avatar e no botão de cada escolha de pessoa; a cor na janela da pessoa; a Nova pessoa ou pet com o campo Cor, na menos usada; o De quem (da janela
// de compromisso e dos Gráficos) na cor da pessoa do calendário.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render, text, click } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { colorById, colorVars } = await import("../../frontend/src/helpers/util.js");
const { personColor, calColor } = await import("../../frontend/src/screens/family/calendar-owners.js");
const { whoseField } = await import("../../frontend/src/screens/reports/charts.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const icon = (n) => `<svg data-i="${n}"/>`;

// as pessoas da casa (inventadas): a Ana em rosa, o Beto em menta e o Rex, um pet, em ouro
const PEOPLE = [
  { name: "Ana", person: "person.ana", cor: "rosa" },
  { name: "Beto", person: "person.beto", cor: "menta" },
  { name: "Rex", pet: true, cor: "ouro" },
];
const color = (id) => colorVars(colorById(id), false);

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  app._home = { ...(app._home || {}), people: PEOPLE.map((p) => ({ ...p })) };
  app._dark = false;
  return app;
}

describe("1.213.0: a cor das pessoas e dos pets", () => {
  it("a cor vem do índice, achada pelo nome como nos outros apps; fora da lista, a de antes", async () => {
    const app = await newApp();
    assert.equal(app._pColor("Ana").id, "rosa");
    assert.equal(app._pColor("ana").id, "rosa");
    assert.equal(app._pColor("Beto Lima").id, "menta", "o primeiro nome, de uma pessoa só");
    assert.ok(app._pColor("Zeca"), "fora da lista: a cor de antes (a do calendário ou a livre)");
    assert.equal(personColor(app, "Rex"), color("ouro"));
    assert.equal(personColor(app, ""), "", "sem nome: neutro");
    assert.equal(personColor({}, "Ana"), "", "fora do app: neutro");
  });

  it("Mais › Família: o avatar na cor; na janela da pessoa, o campo Cor com a de hoje marcada", async () => {
    const app = await newApp();
    const v = app._renderAlertsPanel();
    const h = render(v).html;
    assert.ok(h.includes(`<span class="avatar pc" style="${color("rosa")}" aria-hidden="true">A</span>`), "o avatar da Ana em rosa");
    assert.ok(h.includes(`class="avatar pc" style="${color("ouro")}" aria-hidden="true">`), "o do Rex em ouro");
    click(v, /^A Ana /);
    assert.equal(app._sheet, "pessoa");
    assert.deepEqual([app._form.mode, app._form.name, app._form.cor, app._form.era.cor], ["edit", "Ana", "rosa", "rosa"]);
    const dialog = app._renderPersonSheet();
    assert.match(text(dialog), /^Editar Ana .* Cor Vermelho Coral Laranja Ouro Verde Menta Turquesa Azul Índigo Lilás Rosa Grafite Alergias .* Salvar$/, "cada cor com o nome escrito");
    const jh = render(dialog).html;
    assert.equal((jh.match(/class="tsw /g) || []).length, 12, "as 12 da paleta");
    assert.match(jh, /class="tsw on" role="radio" aria-checked="true" style="--a:#FF77A9"/);
    click(dialog, "Azul");
    assert.equal(app._form.cor, "azul");
    assert.equal(app._storeSave("pessoa"), "_savePerson", "fechar sem salvar pergunta, como nas outras janelas");
    assert.equal(app._hasChanged(), true);
    await app._savePerson();
    await waits(20);
    assert.deepEqual(app._app("people", null).Ana, { cor: "azul" }, "só a cor, que foi o que mudou");
    assert.equal(app._sheet, null);
  });

  it("o nome comprido é guardado inteiro, até o tamanho do campo", async () => {
    const app = await newApp();
    const long = "Maria Aparecida da Conceição dos Santos de Oliveira";
    app._openPerson({});
    app._setForm({ name: ` ${long} ` });
    await app._savePerson();
    assert.ok(app._app("people", null)[long], Object.keys(app._app("people", null)).join());
  });

  it("a cor de um pet do app vai junto com o que já tinha", async () => {
    const app = await newApp();
    await app._saveAppPrefs({ people: { Rex: { pet: true, care: "Ana" } } });
    app._openPersonEdit({ name: "rex", pet: true, care: "Ana", cor: "ouro" });
    assert.equal(app._form.daqui, true, "a chave de antes (Rex), com outra maiúscula");
    app._setForm({ cor: "coral" });
    await app._savePerson();
    await waits(20);
    assert.deepEqual(app._app("people", null), { Rex: { pet: true, care: "Ana", cor: "coral" } });
    app._pColor = undefined;
    app._openPersonEdit({ name: "Beto", cor: "menta" });
    assert.equal(app._form.cor, "menta", "sem o _pColor: a cor do índice");
    app._openPersonEdit({ name: "Zé" });
    assert.equal(app._form.cor, "", "sem nada: nenhuma marcada");
  });

  it("1.247.0 (EC-S03): as Alergias na janela da pessoa: marca, desmarca, a Outra e só o que mudou; o pet não tem", async () => {
    const app = await newApp();
    await app._saveAppPrefs({ people: { Beto: { cor: "menta" }, Rex: { pet: true } } });
    app._openPersonEdit({ name: "Beto", cor: "menta" });
    const dialog = () => app._renderPersonSheet();
    assert.match(text(dialog()), /Alergias Leite Lactose Glúten Ovo Amendoim Castanhas Soja Peixe Frutos do mar Gergelim Outra O EconomIA avisa/);
    click(dialog(), "Glúten");
    click(dialog(), "Leite");
    click(dialog(), "Ovo");
    click(dialog(), "Ovo");
    assert.match(text(dialog()), /Alergias · Leite, Glúten/);
    click(dialog(), "Outra");
    app._setForm({ alergia_outra: " kiwi ,, corante" });
    assert.match(text(dialog()), /Alergias · Leite, Glúten, kiwi, corante/);
    await app._savePerson();
    await waits(20);
    assert.deepEqual(app._app("people", null).Beto, { cor: "menta", alergias: ["leite", "gluten"], alergia_outra: "kiwi, corante" });
    app._openPersonEdit({ name: "Beto", cor: "menta" });
    assert.equal(app._form.outra, true, "já aberta, com o escrito");
    click(dialog(), "Outra");
    click(dialog(), "Leite");
    click(dialog(), "Glúten");
    await app._savePerson();
    await waits(20);
    assert.deepEqual(app._app("people", null).Beto, { cor: "menta" }, "sem nada: as duas chaves saem");
    app._openPersonEdit({ name: "Rex", pet: true });
    assert.doesNotMatch(text(dialog()), /Alergias/);
  });

  it("Nova pessoa ou pet: o campo Cor, já na menos usada, vai junto ao salvar", async () => {
    const app = await newApp();
    app._openPerson();
    assert.equal(app._form.cor, "turquesa", "rosa, menta e ouro estão tomadas: a primeira livre");
    const v = app._renderPersonSheet();
    assert.match(text(v), /Perfil .* Cor Vermelho Coral Laranja Ouro Verde Menta Turquesa Azul Índigo Lilás Rosa Grafite Adicionar e abrir outro Adicionar$/);
    click(v, "Lilás");
    app._setForm({ name: "Caio" });
    await app._savePerson();
    await waits(20);
    assert.deepEqual(app._app("people", null).Caio, { cor: "lilas" });
    app._openPerson({ fromAvisos: true });
    assert.equal(app._form.cor, "turquesa", "também pelo Adicionar do alto de Família");
  });

  it("as escolhas de pessoa: o botão na cor dela (o pontinho é o avatar; marcado, o fundo tingido), o Todos e o Ninguém neutros", async () => {
    const app = await newApp();
    // Quem toma, num remédio
    app._openKindForm({ kind: "remedio" });
    const who = render(app._whoField("Quem toma", { pets: true })).html;
    assert.ok(who.includes(`class="pick person list " style="${color("rosa")}"`), "a Ana");
    assert.ok(who.includes(`style="${color("ouro")}"`), "o Rex, pet, no remédio");
    app._setForm({ who: "Beto" });
    assert.ok(render(app._whoField("Quem toma", { pets: true })).html.includes(`class="pick person list on" style="${color("menta")}"`), "marcado: o .pick.list.on");
    // Alterar várias de uma vez: Quem faz
    app._cselPicked = () => [{ kind: "rotina" }, { kind: "rotina" }];
    app._openSheet("catbulk", { kind: "rotina", quem: undefined, pontos: undefined, comodos: undefined, saving: false });
    const alt = render(app._renderCatBulkSheet()).html;
    assert.ok(alt.includes(`class="pick person list " style="${color("rosa")}"`), "Quem faz, no Alterar");
    assert.doesNotMatch(alt, /pick person list [^"]*" style="[^"]*#F2C14E/, "o pet fora do Quem faz");
    // De quem é o calendário: as pessoas na cor delas, Ninguém neutro
    const cal = app._cals().find((c) => c.canCreate);
    app._openCalSheet(cal);
    const owner = render(app._renderCalOwner(cal)).html;
    assert.ok(owner.includes(`class="pick person list " style="${color("rosa")}"`));
    assert.match(owner, /class="pick person  on" style="" data-on-click="\d+"><span class="avatar sm"><svg[\s\S]*?<\/svg><\/span><span>Ninguém/, "Ninguém neutro (e marcado: o calendário sem dono)");
  });

  it("Quem cuida e o placar (Quem fez, Quem participa, Quem recebe o lembrete): o ícone e o fundo na cor da pessoa", async () => {
    const app = await newApp();
    app._home.people = app._home.people.map((p) => ({ ...p, phone: !p.pet }));
    await app._saveAppPrefs({ alerts: { meds: true, caregivers: ["Ana"] } });
    const notices = render(app._renderAlertsPanel("aviso")).html;
    assert.ok(notices.includes(`class="pick who-p list on" style="${color("rosa")}"`), "a Ana, marcada");
    assert.ok(notices.includes(`class="pick who-p list " style="${color("menta")}"`));
    assert.match(notices, /who-p list on"[^>]*><svg class="i dot-ic"/, "o ícone da pessoa na cor (.dot-ic)");
  });

  it("o De quem do compromisso e dos Gráficos: o calendário de uma pessoa na cor dela; o de ninguém, na cor dele", async () => {
    const app = await newApp();
    const [personal, other] = app._writable();
    await app._saveAppPrefs({ people: { Ana: { cal: personal.id } } });
    app._donosMemo = null;
    assert.equal(calColor(app, personal), color("rosa"), "o calendário da Ana, em rosa");
    assert.equal(calColor(app, other), colorVars(other.color, false), "sem dono: a cor do calendário");
    assert.equal(calColor({}, other), colorVars(other.color, undefined), "fora do app: a do calendário");
    assert.equal(calColor(app, { id: "calendar.x" }), "", "sem cor nenhuma: neutro");
    assert.equal(calColor(app, null), "");
    app._openForm({});
    const who = render(app._renderWhoseField(app._form, app._writable())).html;
    assert.ok(who.includes(`style="${color("rosa")}"`), "a janela de compromisso");
    const graph = render(whoseField(app, icon, app._cals().filter((c) => !c.hidden), "", () => {})).html;
    assert.ok(graph.includes(`class="pick list " style="${color("rosa")}"`), "o De quem é dos Gráficos e do Relatório");
  });

  // O mesmo nome tinha uma cor na janela do compromisso e outra no remédio, no Trazer e no Exportar
  it("1.221.0: o calendário da Ana na cor dela em toda escolha: o remédio, o Trazer compromissos, o Trazer uma lista e o Exportar", async () => {
    const app = await newApp();
    const [personal, other] = app._writable();
    await app._saveAppPrefs({ people: { Ana: { cal: personal.id } } });
    app._donosMemo = null;
    const button = (h, c, name) => {
      const b = h.split("<button").find((x) => new RegExp(`class="pick list[^>]*>(?:<span class="dot"></span>)<span>${name}</span>`).test(x));
      assert.ok(b, `o botão ${name}`);
      assert.ok(b.includes(`style="${c}"`), `${name}: ${b.slice(0, 200)}`);
    };
    const ana = (h) => button(h, color("rosa"), "Ana");
    const noOwner = (h) => button(h, colorVars(other.color, false), app._calLabel(other));
    app._openKindForm({ kind: "remedio" });
    ana(render(app._renderFormSheet()).html);
    for (const [dialog, form, drawing] of [
      ["export", { cals: [], range: "12m" }, "_renderExportSheet"],
      ["import", { step: "review", items: [], images: [], provider: "ics", fileName: "agenda.ics", target: personal.id }, "_renderImportSheet"],
      ["bring", { step: "review", preview: { name: "Casa", items: [], canDelete: false }, chosen: [], cal: "" }, "_renderBringSheet"],
    ]) {
      app._openSheet(dialog, form);
      const h = render(app[drawing]()).html.replace(/class="pick list on"/g, 'class="pick list "');
      ana(h);
      noOwner(h);
    }
    // e nenhum botão de escolha novo lê a cor do calendário direto
    const { readdirSync, readFileSync } = await import("node:fs");
    const folder = new URL("../../frontend/src/", import.meta.url);
    const wrong = readdirSync(folder).filter((f) => f.endsWith(".js")).flatMap((f) => (readFileSync(new URL(f, folder), "utf8").match(/class="pick[^`]*?style=\$\{colorVars\((c|cal|x)\.color/g) || []).map((x) => `${f}: ${x.slice(0, 60)}`));
    assert.deepEqual(wrong, [], "num botão de escolha, a cor de um calendário vem do corCal (calendar-owners.js)");
  });

  it("os Remédios de hoje: o avatar de quem toma na cor dela", async () => {
    const app = await newApp();
    const dose = (key, who) => ({ key, who, summary: "Cálcio", state: "depois", taken: false, allDay: false, start: new Date(app._now + 7200000).toISOString(), end: new Date(app._now + 7260000).toISOString() });
    app._home.meds = [dose("k1", "Ana"), dose("k2", "Rex"), dose("k3", "")];
    const h = render(app._renderMedsPanel()).html;
    assert.ok(h.includes(`<span class="avatar pc" style="${color("rosa")}">A</span><b>Ana</b>`), "a Ana em rosa");
    assert.ok(h.includes(`<span class="avatar pc" style="${color("ouro")}">`), "o Rex em ouro");
    assert.ok(h.includes(`<span class="avatar " style="">`), "Sem pessoa: neutro");
  });
});
