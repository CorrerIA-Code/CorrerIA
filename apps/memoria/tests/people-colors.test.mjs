// MemorIA 1.113.0: a cor de cada cômodo, a do InventarIA, e de cada pessoa e pet, a da CronologIA, igual em
// todos os apps: o pontinho na cor e, marcado, o fundo tingido e a borda (o .pick.list das categorias); o
// ícone do grupo de Agrupar por na cor; o resto da tela na cor do app. O tests/colors_check.py confere na prévia.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { CronologiaPeople } from "../rootfs/app/integrations/cronologia-people.js";
import { PEOPLE_COLORS, peopleOfCronologia, personByName, colorOfPerson } from "../rootfs/app/shared/people-colors.js";
import { PALETTE } from "../frontend/src/helpers/util.js";
import { tmpDir } from "./_helpers.mjs";

const app = fs.readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const mock = fs.readFileSync(new URL("../frontend/preview/mock-api.js", import.meta.url), "utf8");

describe("1.113.0: integrations/cronologia-people.js, as pessoas da CronologIA com a cor", () => {
  const home = (content) => {
    const root = tmpDir("memoria-cr-");
    if (content !== undefined) {
      fs.mkdirSync(path.join(root, "cronologia"));
      fs.writeFileSync(path.join(root, "cronologia", "integracao.json"), typeof content === "string" ? content : JSON.stringify(content));
    }
    return root;
  };
  it("lê o pessoas do integracao.json de lá, limpo", () => {
    const p = new CronologiaPeople({ shareRoot: home({ app: "cronologia", pessoas: [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "Zé", cor: "roxo" }] }) });
    assert.deepEqual(p.lista(), [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }]);
    assert.deepEqual(new CronologiaPeople({ shareRoot: home({ app: "CronologIA", pessoas: [{ nome: "Ana", cor: "rosa" }] }) }).lista().length, 1, "o nome de antes");
  });
  it("sem a CronologIA, com outro app, com o arquivo quebrado ou antigo (sem pessoas): ninguém", () => {
    assert.deepEqual(new CronologiaPeople({ shareRoot: home() }).lista(), []);
    assert.deepEqual(new CronologiaPeople({ shareRoot: home({ app: "resolvia", pessoas: [{ nome: "Ana", cor: "rosa" }] }) }).lista(), []);
    assert.deepEqual(new CronologiaPeople({ shareRoot: home("{quebrado") }).lista(), []);
    assert.deepEqual(new CronologiaPeople({ shareRoot: home({ app: "cronologia" }) }).lista(), []);
  });
  it("guarda o que leu por 15 s", () => {
    const root = home({ app: "cronologia", pessoas: [{ nome: "Ana", cor: "rosa" }] });
    let now = 1000;
    const p = new CronologiaPeople({ shareRoot: root, now: () => now });
    assert.equal(p.lista()[0].cor, "rosa");
    fs.writeFileSync(path.join(root, "cronologia", "integracao.json"), JSON.stringify({ app: "cronologia", pessoas: [{ nome: "Ana", cor: "azul" }] }));
    now += 14999;
    assert.equal(p.lista()[0].cor, "rosa");
    now += 1;
    assert.equal(p.lista()[0].cor, "azul");
  });
});

describe("1.113.0: shared/people-colors.js (igual na CronologIA e no ResolvIA)", () => {
  it("a lista limpa e a cor pelo nome", () => {
    assert.deepEqual(PEOPLE_COLORS, PALETTE.map((c) => c.id), "a paleta da tela");
    const j = { pessoas: [{ nome: " Ana ", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "ana", cor: "azul" }, { nome: "", cor: "rosa" }, null, { nome: 3, cor: "rosa" }, { nome: "Beto", pet: "sim", cor: "menta" }] };
    assert.deepEqual(peopleOfCronologia(j), [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "Beto", pet: false, cor: "menta" }]);
    assert.deepEqual(peopleOfCronologia(null), []);
    assert.equal(peopleOfCronologia({ pessoas: Array.from({ length: 90 }, (_, i) => ({ nome: `P${i}`, cor: "rosa" })) }).length, 80, "até 80");
    const long = (n) => peopleOfCronologia({ pessoas: [{ nome: "x".repeat(n), cor: "rosa" }] })[0].nome.length;
    assert.deepEqual([long(60), long(300)], [60, 200], "o nome inteiro, até o tamanho que o CronologIA aceita");
    const itemList = peopleOfCronologia(j);
    assert.equal(colorOfPerson(itemList, "ANA"), "rosa");
    assert.equal(colorOfPerson(itemList, "Zé"), "", "sem achar: neutro");
    assert.equal(colorOfPerson([{ nome: "Lia", cor: "nada" }], "Lia"), "", "uma cor fora da paleta: neutro");
  });
  it("o nome inteiro sem acento; senão o primeiro nome, de uma pessoa só", () => {
    const itemList = [{ nome: "Ana Souza", cor: "azul" }, { nome: "Beto", cor: "verde" }, { nome: "Beto Lima", cor: "rosa" }, { name: "Rex", cor: "ouro" }];
    assert.equal(personByName(itemList, "Ána SOUZA").cor, "azul");
    assert.equal(personByName(itemList, "ana").cor, "azul");
    assert.equal(personByName(itemList, "Beto").cor, "verde");
    assert.equal(personByName(itemList, "Beto Silva"), null, "dois Betos: neutro");
    assert.equal(personByName(itemList, " rex ").cor, "ouro");
    assert.equal(personByName(itemList, ""), null);
    assert.equal(personByName(null, "Ana"), null);
    assert.equal(personByName([null, { nome: "Ana" }], "Ana").nome, "Ana");
  });
});

describe("1.113.0: na tela, os botões de cômodo e de pessoa na cor deles", () => {
  it("as pessoas com a cor chegam pelo bootstrap e pelo memoria/people", () => {
    assert.ok(app.includes("this._pessoas = Array.isArray(res.pessoas) ? res.pessoas : [];"));
    assert.ok(app.includes("if (Array.isArray(r.pessoas)) this._pessoas = r.pessoas;"));
    assert.match(mock, /pessoas: PEOPLE_LIST, ai:/, "a prévia imita");
    assert.match(mock, /\{ id: "cozinha", nome: "Cozinha", itens: 2, cor: "laranja" \}/);
  });
  it("o Cômodo do bloco: o pontinho no lugar da porta; marcado, o fundo tingido (pick list)", () => {
    assert.ok(app.includes('return html`<button class="pick ${color ? "list" : ""} ${sel.includes(c.id) ? "on" : ""}" style=${color} aria-pressed=${sel.includes(c.id) ? "true" : "false"} @click=${() => toggle(c.id)}>${color ? html`<span class="dot"></span>` : icon("door-open")}'));
  });
  it("De quem (Blocos e Buscar), o De quem é do bloco e o do Alterar: a pessoa na cor dela; Todos neutro", () => {
    assert.ok(app.includes('[...this._whoNames().map((n) => [n, n, "user-round", this._personColor(n)]), ["*", "Todos", "users", ""]]'));
    assert.ok(app.includes('style=${color} role="radio"') && app.includes('${color ? html`<span class="dot"></span>` : icon(ic)}<span>${name}</span>'));
    assert.ok(app.includes('const color = n ? this._personColor(n) : "";'));
    assert.ok(app.includes('${color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}'));
    assert.ok(app.includes('pick("owner", p, p, this._personColor(p) ? null : "user-round", this._personColor(p) || null)'));
  });
  it("Agrupar por › Cômodo e › De quem é: o ícone do grupo na cor (como as categorias)", () => {
    assert.ok(app.includes('ic: "door-open", cor: c.cor })'));
    assert.ok(app.includes('ic: "user-round", cor: colorOfPerson(this._pessoas || [], n) })'));
    assert.ok(app.includes('const cv = g.cor ? colorVars(colorById(g.cor) || colorById("grafite"), this._dark) : "";'), "o grupo sem cor, neutro");
  });
});
