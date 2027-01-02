// Os dados da casa (rootfs/app/data/store.js), os casos de canto: o que o Store recusa e diz por quê, um arquivo
// de backup estragado ou de outra versão, o arquivo que não abre ou não grava, e as Versões anteriores (as 3 últimas).
// Uma casa inventada (Ana e Beto).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store, normalize, MAX_TEXT } from "../rootfs/app/data/store.js";
import { home } from "./fixtures/home.mjs";
import { tmpDir, fakeLog, kept } from "./_helpers.mjs";

function house(touches) {
  const dir = tmpDir("memoria-store-");
  const data = home();
  if (touches) touches(data);
  fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(data));
  const log = fakeLog();
  const store = new Store(dir, log);
  return { dir, store, log };
}
/** O limite: a frase inteira, com o código dela (a tela mostra a frase sozinha). */
const refusal = (fn, msg) => assert.throws(fn, (e) => e.code === "invalid_format" && (msg instanceof RegExp ? msg.test(e.message) : e.message === msg));

test("blocos: o que o Store recusa (e a mensagem), o nome vazio, a ordem e o tempo do Fica no Agora", () => {
  const { store } = house();
  refusal(() => store.saveBlock(null), "bloco inválido");
  refusal(() => store.saveBlock({ name: 7 }), "nome precisa ser texto");
  refusal(() => store.saveBlock({ name: "Remédios", times: "07:00" }), "horários inválidos");
  refusal(() => store.saveBlock({ name: "Remédios", times: ["25:99"] }), "horário inválido: 25:99");
  const b = store.saveBlock({ name: "   ", times: ["19:00", "07:00", "07:00"], order: 7, dur: 60 });
  assert.equal(b.name, "Sem nome");
  assert.deepEqual(b.times, ["07:00", "19:00"]);
  assert.equal(b.order, 7);
  assert.equal(b.dur, 60);
  store.saveBlock({ id: b.id, order: 1.5 });
  assert.equal(store.block(b.id).order, 7, "uma ordem que não é inteira fica como estava");
  refusal(() => store.deleteBlock("naoexiste01"), "bloco não existe");
  // Os ajustes de um bloco que outro aparelho apagou (antes, nascia um «Novo bloco»)
  const n = store.data.blocks.length;
  assert.throws(() => store.saveBlock({ id: "naoexiste01", color: "azul" }), (e) => e.code === "gone" && e.message === "Este bloco foi apagado em outro aparelho");
  assert.equal(store.data.blocks.length, n);
});

test("onde o bloco fica: os cômodos e os equipamentos entram uma vez cada, ficam quando se muda outra coisa, e a lista vazia os tira", () => {
  const { store } = house();
  const { id } = store.saveBlock({ name: "Manuais", rooms: ["sala", "sala", "cozinha"], equips: ["tv-001", "não serve"] });
  const where = () => [store.block(id).rooms, store.block(id).equips];
  assert.deepEqual(where(), [["sala", "cozinha"], ["tv-001"]]);
  store.saveBlock({ id, name: "Manuais da casa" });
  assert.deepEqual(where(), [["sala", "cozinha"], ["tv-001"]]);
  store.saveBlock({ id, rooms: [] });
  assert.deepEqual(where(), [undefined, ["tv-001"]]);
  refusal(() => store.saveBlock({ id, equips: "tv-001" }), "equipamentos inválidos");
  store.saveBlock({ id, equips: null });
  assert.deepEqual(where(), [undefined, undefined]);
});

test("os prazos do bloco: ficam quando se muda outra coisa, e vazio volta ao de início; fora do que vale, a recusa", () => {
  const { store } = house();
  const { id } = store.saveBlock({ name: "Receitas", parado: 90, vence: 45 });
  const days = () => [store.block(id).parado, store.block(id).vence];
  store.saveBlock({ id, name: "Receitas da casa" });
  assert.deepEqual(days(), [90, 45]);
  for (const bad of [{ parado: 1 }, { parado: 3651 }, { vence: 366 }, { vence: 2.5 }]) refusal(() => store.saveBlock({ id, ...bad }), "prazo inválido");
  store.saveBlock({ id, parado: 2, vence: 365 });
  assert.deepEqual(days(), [2, 365]);
  assert.deepEqual([normalize(store.data).blocks.find((b) => b.id === id)].map((b) => [b.parado, b.vence]), [[2, 365]], "e voltam de um arquivo");
  store.saveBlock({ id, parado: null });
  assert.deepEqual(days(), [undefined, 365]);
});

test("quantos blocos a casa quiser: o 201º entra", () => {
  const { store } = house((d) => {
    for (let i = d.blocks.length; i < 600; i++) d.blocks.push({ id: `bloco${String(i).padStart(6, "0")}`, name: `Bloco ${i}` });
  });
  assert.equal(store.data.blocks.length, 600);
  assert.equal(store.saveBlock({ name: "Mais um da Ana" }).name, "Mais um da Ana");
  assert.equal(store.data.blocks.length, 601);
});

test("categorias: inválida, sem nome, a ordem", () => {
  const { store } = house();
  refusal(() => store.saveCategory(null), "categoria inválida");
  refusal(() => store.saveCategory({}), "Dê um nome à categoria.");
  refusal(() => store.saveCategory({ name: null }), "Dê um nome à categoria.");
  const c = store.saveCategory({ name: "Saúde", order: 5 });
  assert.equal(c.order, 5);
  assert.equal(c.color, "grafite");
  store.saveCategory({ id: c.id, color: "verde" });
  assert.equal(store.category(c.id).name, "Saúde", "mudar só a cor não mexe no nome");
  assert.equal(store.category(c.id).color, "verde");
});

test("folhas: inválida, de um bloco que não existe, o id e a hora que o aparelho manda, e a mudança mais velha recusada", () => {
  const { store } = house();
  refusal(() => store.savePage(null), "folha inválida");
  refusal(() => store.savePage({ block: "naoexiste01", text: "x" }), "bloco não existe");
  refusal(() => store.savePage({ id: "pg000000001", block: "naoexiste01" }), "bloco não existe");
  const before = Date.now() - 3600000;
  const p = store.savePage({ id: "doaparelho01", block: "mercado0001", text: "Feira da Ana", created: before });
  assert.equal(p.id, "doaparelho01");
  assert.equal(p.created, before);
  const q = store.savePage({ id: "x", block: "mercado0001", text: "Feira do Beto", created: Date.now() + 864e5 });
  assert.match(q.id, /^[0-9a-f]{12}$/, "um id que não serve: um novo");
  assert.ok(q.created <= Date.now(), "a hora do futuro não vale");
  assert.throws(() => store.savePage({ id: p.id, text: "versão velha", base: p.updated - 1 }), (e) => e.code === "conflict" && e.page.text === "Feira da Ana");
  // a mesma mudança (o mesmo texto) não é conflito
  assert.equal(store.savePage({ id: p.id, text: "Feira da Ana", base: p.updated - 1 }).text, "Feira da Ana");
  assert.equal(store.deletePage("naoexiste01"), false);
});

test("revisão: só os horários, o tempo ou o bloco não mudam a hora do texto; quem está escrevendo não leva conflito falso", () => {
  const { store } = house();
  const p = store.savePage({ block: "mercado0001", text: "Feira da Ana" });
  const base = p.updated;
  const t0 = Date.now;
  Date.now = () => base + 60000; // um minuto depois, outro aparelho (ou o CorrerIA) muda só os horários e o bloco
  try {
    assert.equal(store.savePage({ id: p.id, times: ["08:00"], dur: 30 }).updated, base);
    assert.equal(store.savePage({ id: p.id, block: "ideias00001" }).updated, base);
    // a tela que estava escrevendo, com a base de antes: salva, sem conflito (antes, o texto dela virava folha nova)
    const saves = store.savePage({ id: p.id, block: "ideias00001", text: "Feira da Ana e do Beto", base });
    assert.equal(saves.text, "Feira da Ana e do Beto");
    assert.deepEqual([saves.times, saves.dur, saves.updated], [["08:00"], 30, base + 60000], "os horários ficam; o texto mudou: a hora nova");
    // e o texto mudado em outro aparelho continua sendo conflito
    assert.throws(() => store.savePage({ id: p.id, text: "versão velha", base }), (e) => e.code === "conflict");
  } finally {
    Date.now = t0;
  }
});

test("1.119.0: duas pessoas na mesma folha: linhas diferentes se juntam; a mesma linha é conflito; apagada no meio, a tela fica sabendo", () => {
  const { store } = house();
  const p = store.savePage({ block: "mercado0001", text: "Feira\n☐ Pão\n☐ Leite" });
  const [base, before] = [p.updated, p.text];
  const ana = store.savePage({ id: p.id, text: "Feira da Ana\n☐ Pão\n☐ Leite", base, antes: before }).updated;
  assert.ok(ana > base, "a versão é sempre maior que a de antes, também no mesmo instante");
  assert.equal(store.savePage({ id: p.id, text: "Feira\n☐ Pão\n☐ Leite integral", base, antes: before }).text, "Feira da Ana\n☐ Pão\n☐ Leite integral");
  const conflict = (e) => e.code === "conflict" && e.page.id === p.id;
  assert.throws(() => store.savePage({ id: p.id, text: "Feira do Beto\n☐ Pão\n☐ Leite", base, antes: before }), conflict);
  assert.throws(() => store.savePage({ id: p.id, text: "Feira\n☐ Pão\n☐ Leite\nx", base }), conflict, "uma tela aberta antes da atualização não diz de onde partiu");
  store.savePage({ id: p.id, text: `${before}\n${"x".repeat(MAX_TEXT - 100)}`, base, antes: before });
  assert.throws(() => store.savePage({ id: p.id, text: `${"y".repeat(100)}\n${before}`, base, antes: before }), conflict, "as duas juntas não cabem numa folha");
  store.deletePage(p.id);
  assert.throws(() => store.savePage({ id: p.id, block: "mercado0001", text: "x", base, antes: before }), (e) => e.code === "gone");
  // o Desfazer (sem o antes) cria de novo, com o mesmo id e tudo o que a tela tinha
  const back = store.savePage({ id: p.id, block: "mercado0001", text: before, created: p.created, times: ["07:00"], dur: 60 });
  assert.deepEqual([back.id, back.created, back.times, back.dur], [p.id, p.created, ["07:00"], 60]);
});

test("1.119.0: as partes de um texto repartido ficam em ordem, também com o relógio do aparelho adiantado", () => {
  const { store } = house();
  const t0 = Date.now;
  Date.now = () => 1800000000000;
  try {
    const parts = ["a", "b", "c"].map((text, i) => store.savePage({ block: "mercado0001", text, created: 1800000000500 + i }));
    assert.deepEqual(parts.map((p) => p.created), [1800000000000, 1800000000001, 1800000000002]);
  } finally {
    Date.now = t0;
  }
});

test("1.119.0: marcar uma caixa da folha: só a linha, sobre o texto daqui", () => {
  const { store } = house();
  const p = store.savePage({ block: "mercado0001", text: "☐ Pão\n☐ Leite" });
  store.savePage({ id: p.id, text: "Feira\n☐ Pão\n☑ Leite" }); // outra pessoa, no meio
  assert.equal(store.checkLine(p.id, 0, "Pão", true).text, "Feira\n☑ Pão\n☑ Leite");
  assert.equal(store.checkLine(p.id, 1, "Leite", false).text, "Feira\n☑ Pão\n☐ Leite");
  const before = store.page(p.id).updated;
  assert.equal(store.checkLine(p.id, 1, "Pão", true).updated, before, "já estava marcada");
  assert.throws(() => store.checkLine(p.id, 1, "Bolo", true), (e) => e.code === "changed" && e.page.id === p.id && e.message === "Esta linha mudou em outro aparelho. Marque de novo.");
  assert.throws(() => store.checkLine("naoexiste01", 0, "Pão"), (e) => e.code === "gone");
  refusal(() => store.checkLine(p.id, "0", "Pão"), "linha inválida");
  refusal(() => store.checkLine(p.id, 0, null), "linha inválida");
});

test("1.119.0: o Desfazer do Apagar bloco: ele volta com as folhas e as marcas do Agora", () => {
  const { store } = house();
  const cat = store.saveCategory({ name: "Festas" });
  const b = store.saveBlock({ name: "Festa da Ana", category: cat.id, periods: ["noite"] });
  const p = store.savePage({ block: b.id, text: "☐ Bolo", times: ["18:00"], dur: 60 });
  store.saveMarks(p.id, "2026-11-08T18:00", ["Bolo"]);
  const [block, sheet] = JSON.parse(JSON.stringify([b, p]));
  store.deleteBlock(b.id);
  assert.deepEqual([store.block(b.id), store.page(p.id), (store.data.marks || {})[p.id]], [undefined, undefined, undefined]);
  const back = store.restaurar(b.id);
  assert.deepEqual([back.block, back.pages, back.marks], [block, [sheet], { [p.id]: { at: "2026-11-08T18:00", lines: ["Bolo"] } }]);
  assert.deepEqual([store.block(b.id), store.page(p.id), store.data.marks[p.id].lines], [block, sheet, ["Bolo"]]);
  refusal(() => store.restaurar(b.id), /^Não dá mais para trazer de volta/);
  // a categoria apagada no meio: volta sem ela; sem nenhuma marca, nada muda nas outras
  store.saveMarks(p.id, "2026-11-08T18:00", []);
  store.deleteBlock(b.id);
  store.deleteCategory(cat.id);
  assert.equal("category" in store.restaurar(b.id).block, false);
  // Todos os dos últimos 30 dias (kept.test.mjs), também depois de um backup; com o Começar do zero, nenhum
  const sixItems = Array.from({ length: 6 }, (_, i) => store.saveBlock({ name: `Bloco ${i}` }).id);
  for (const id of sixItems) store.deleteBlock(id);
  assert.equal(store.restaurar(sixItems[0]).block.name, "Bloco 0");
  for (let i = store.data.blocks.length; i < 200; i++) store.saveBlock({ name: `Cheio ${i}` });
  assert.equal(store.restaurar(sixItems[1]).block.name, "Bloco 1", "com 200 blocos, o apagado também volta");
  store.replaceAll(home());
  assert.equal(store.restaurar(sixItems[5]).block.name, "Bloco 5");
  store.erase();
  refusal(() => store.restaurar(sixItems[4]), /^Não dá mais/);
});

test("revisão: a folha grande demais é recusada com o porquê, e não cortada calada", () => {
  const { store } = house();
  const p = store.savePage({ block: "mercado0001", text: "x".repeat(MAX_TEXT) });
  assert.equal(p.text.length, MAX_TEXT, "o máximo cabe");
  refusal(() => store.savePage({ id: p.id, text: "y".repeat(MAX_TEXT + 1) }), `A folha ficaria grande demais (${MAX_TEXT + 1} letras; o máximo é ${MAX_TEXT}). Crie outra folha.`);
  assert.equal(store.page(p.id).text, "x".repeat(MAX_TEXT), "a de antes fica");
  refusal(() => store.savePage({ block: "mercado0001", text: "z".repeat(MAX_TEXT + 5) }), /grande demais/);
});

test("revisão: Marcar no Agora, uma linha sobre as marcas daqui (a da ferramenta, posta no meio, fica)", () => {
  const { store } = house();
  const at = "2026-11-08T09:00";
  store.saveMarks("pg000000002", at, ["Carvão"]); // a ferramenta marcar_no_agora
  // a tela, que ainda não ouviu a do Carvão, marca o Sal grosso: antes mandava só [Sal grosso] e o Carvão saía
  assert.deepEqual(store.markLine("pg000000002", at, "  Sal   grosso "), { at, lines: ["Carvão", "Sal grosso"] });
  assert.deepEqual(store.markLine("pg000000002", at, "Carvão", false), { at, lines: ["Sal grosso"] });
  assert.equal(store.markLine("pg000000002", at, "Sal grosso", false), null, "nenhuma marcada: sem marcas");
  // outro horário da folha começa limpo
  store.markLine("pg000000002", at, "Carvão");
  assert.deepEqual(store.markLine("pg000000002", "2026-11-09T09:00", "Pão"), { at: "2026-11-09T09:00", lines: ["Pão"] });
  refusal(() => store.markLine("pg000000002", at, 3), "linha inválida");
  refusal(() => store.markLine("naoexiste01", at, "Pão"), "a folha não existe mais");
  clearTimeout(store.timer);
});

test("quantas folhas a casa quiser: a de número 20001 entra", () => {
  const { store } = house();
  const extra = Array.from({ length: 20000 - store.data.pages.length }, (_, i) => ({ id: `p${i}`, block: "mercado0001", text: "", times: [] }));
  store.data.pages.push(...extra);
  assert.equal(store.savePage({ block: "mercado0001", text: "Mais uma" }).text, "Mais uma");
  clearTimeout(store.timer);
});

test("marcas do Agora: o horário e as linhas que não servem", () => {
  const { store } = house();
  refusal(() => store.saveMarks("naoexiste01", "2026-11-08T09:00", []), "a folha não existe mais");
  refusal(() => store.saveMarks("pg000000002", "amanhã", ["Carvão"]), "horário inválido");
  refusal(() => store.saveMarks("pg000000002", null, ["Carvão"]), "horário inválido");
  refusal(() => store.saveMarks("pg000000002", "2026-11-08T09:00", "Carvão"), "linhas inválidas");
});

test("a IA de fotos: um nome de entidade que não é de IA não fica", () => {
  const { store } = house();
  store.saveSettings({ app: { ai_photos: "ai_task.leitura" } });
  assert.equal(store.data.app.ai_photos, "ai_task.leitura");
  store.saveSettings({ app: { ai_photos: "light.sala" } });
  assert.equal(store.data.app.ai_photos, undefined);
  store.saveSettings({ app: { ai_photos: null } });
  assert.equal(store.data.app.ai_photos, undefined);
});

test("importar: um bloco simples volta só com o que ele tinha, sem nenhuma opção ligada", () => {
  const block = { id: "simples0001", name: "Recados", color: "azul", paper: "liso", periods: [], times: [], order: 0, created: 1000, updated: 2000 };
  assert.deepEqual(normalize({ blocks: [block], pages: [] }).blocks, [block]);
  const whole = { ...block, nb: true, nb_auto: true, cardapio: true, archived: 1500, parado: 90 };
  assert.deepEqual(normalize({ blocks: [whole], pages: [] }).blocks, [whole]);
});

test("importar: um arquivo que não é backup; um backup com lixo, ids repetidos, nomes que não são texto e blocos demais", () => {
  refusal(() => normalize(null), "Esse arquivo não parece um backup do MemorIA.");
  refusal(() => normalize({ blocks: [] }), /não parece um backup/);
  const raw = {
    blocks: [
      null,
      "texto",
      { id: "repetido01", name: 42, archived: true, dur: 30 },
      { id: "repetido01", name: "Contas do Beto", dur: 7 },
      ...Array.from({ length: 205 }, (_, i) => ({ id: `muitos${String(i).padStart(4, "0")}`, name: `Caderno ${i}` })),
    ],
    pages: [],
    app: { hand: true, sensor: false },
  };
  const n = normalize(raw, { ai_photos: "ai_task.leitura", ai_entity: "ai_task.conversa" });
  assert.equal(n.blocks.length, 207, "todos os que servem");
  assert.equal(n.blocks[0].name, "Sem nome");
  assert.ok(n.blocks[0].archived > 0, "arquivado: true vira a hora de agora");
  assert.equal(n.blocks[0].dur, 30);
  assert.equal(n.blocks[1].name, "Contas do Beto");
  assert.notEqual(n.blocks[1].id, "repetido01", "o id repetido ganha outro");
  assert.equal(n.blocks[1].dur, undefined, "7 minutos não é um tempo do Fica no Agora");
  assert.deepEqual([n.app.hand, n.app.sensor, n.app.ai_photos, n.app.ai_entity], [true, false, "ai_task.leitura", "ai_task.conversa"]);
});

/** Os arquivos da pasta: os nomes, sem o memoria.json.ilegivel-<data> nem o memoria.db.ruim-<data> (a data muda), que viram «ilegivel» e «ruim». */
const files = (dir) => fs.readdirSync(dir).map((f) => f.replace(/^memoria\.(?:json\.(ilegivel)|db\.(ruim))-\d{8}-\d{6}$/, "$1$2")).sort();

test("revisão: o arquivo que não abre nunca vira a casa de exemplo; sem versão boa, a casa abre vazia e nada é gravado por cima", () => {
  const dir = tmpDir("memoria-store-");
  fs.writeFileSync(path.join(dir, "memoria.json"), '{"blocks": [{"id": "cortado'); // cortado no meio da gravação
  const log = fakeLog();
  const s = new Store(dir, log);
  assert.match(log.of("warn")[0], /^Não consegui ler .*memoria\.json: .*Nenhuma versão anterior abre: nada é gravado por cima até restaurar um backup, importar ou começar do zero\.$/);
  assert.deepEqual([s.data.blocks, s.data.pages], [[], []], "nada do exemplo (Diário, Rascunhos)");
  assert.deepEqual(s.data.app, {}, "nem as opções de uma casa nova (sensor, controle por pessoa, Tela cheia)");
  s.saveBlock({ name: "Ana" });
  s.flush();
  assert.deepEqual(files(dir), ["memoria.json"]);
  assert.equal(fs.readFileSync(path.join(dir, "memoria.json"), "utf8"), '{"blocks": [{"id": "cortado', "o arquivo ruim, inteiro");
  // Restaurar um backup: a casa dele entra, e o arquivo ruim fica guardado ao lado
  s.replaceAll(home(), "antes-de-restaurar");
  assert.deepEqual(files(dir), ["ilegivel", "memoria.json"], "nem virou versão");
  const kept = fs.readdirSync(dir).find((f) => f.startsWith("memoria.json.ilegivel-"));
  assert.equal(fs.readFileSync(path.join(dir, kept), "utf8"), '{"blocks": [{"id": "cortado', "inteiro");
  // abre de novo: a casa do backup, sem aviso
  const log2 = fakeLog();
  assert.equal(new Store(dir, log2).data.blocks.length, 4);
  assert.deepEqual(log2.of("warn"), []);
});

test("revisão: o Começar do zero no arquivo que não abre: o app recomeça e volta a gravar", () => {
  const dir = tmpDir("memoria-store-");
  fs.writeFileSync(path.join(dir, "memoria.json"), "{ estragado");
  const s = new Store(dir, fakeLog());
  s.erase();
  assert.deepEqual(files(dir), ["ilegivel", "memoria.json"]);
  s.saveBlock({ name: "Ana" });
  s.flush({ version: false });
  assert.deepEqual(kept(dir).blocks.map((b) => b.name), ["Ana"]);
});

test("revisão: o arquivo que não abre: a casa volta pela versão anterior mais nova que abre", () => {
  const { dir, store } = house();
  store.flush({ version: false });
  const vdir = path.join(dir, "versoes");
  fs.mkdirSync(vdir);
  const stale = home();
  stale.blocks = stale.blocks.slice(0, 1);
  stale.app = { hand: true, owners_off: true };
  fs.writeFileSync(path.join(vdir, "memoria-20261101-100000-auto.json"), JSON.stringify(stale));
  fs.writeFileSync(path.join(vdir, "memoria-20261102-100000-auto.json"), JSON.stringify(home()));
  fs.writeFileSync(path.join(vdir, "memoria-20261103-100000-auto.json"), "{ também estragada");
  fs.writeFileSync(path.join(vdir, "memoria-20261104-100000-auto.json"), "{}");
  fs.writeFileSync(path.join(dir, "memoria.db"), "");
  const log = fakeLog();
  const s = new Store(dir, log);
  assert.match(log.of("warn")[0], /Abri a versão anterior memoria-20261102-100000-auto\.json\.$/);
  assert.deepEqual(s.data.blocks.map((b) => b.name), ["Mercado", "Reforma da cozinha", "Inglês", "Ideias soltas"]);
  assert.equal(s.data.pages.length, 6);
  assert.equal("sensor" in s.data.app, false, "a casa de antes, sem as opções de casa nova");
  assert.deepEqual(kept(dir).blocks.length, 4, "já salva");
  assert.equal(fs.readdirSync(vdir).length, 4, "o arquivo ruim não virou versão (tiraria uma boa)");
  // nenhuma versão abre: a casa vazia
  const d2 = tmpDir("memoria-store-");
  fs.mkdirSync(path.join(d2, "versoes"));
  fs.writeFileSync(path.join(d2, "versoes", "memoria-20261101-100000-auto.json"), "{ estragada");
  fs.writeFileSync(path.join(d2, "memoria.json"), "{ estragado");
  const log2 = fakeLog();
  assert.deepEqual(new Store(d2, log2).data.blocks, []);
  assert.match(log2.of("warn")[0], /Nenhuma versão anterior abre: /);
});

test("revisão: só a casa sem o arquivo é casa nova; um arquivo que não é o do MemorIA ou sem os blocos não derruba", () => {
  for (const bad of ["null", "42", '"texto"', "[1, 2]"]) {
    const dir = tmpDir("memoria-store-");
    fs.writeFileSync(path.join(dir, "memoria.json"), bad);
    const log = fakeLog();
    const s = new Store(dir, log);
    assert.match(log.of("warn")[0], /: o memoria\.json não tem os dados do módulo\./, bad);
    assert.deepEqual(s.data.blocks, [], bad);
    assert.deepEqual(files(dir), ["memoria.json"], bad);
  }
  // um objeto sem os blocos (antes: TypeError em seed.blocks, e o app caía ao abrir)
  const d2 = tmpDir("memoria-store-");
  fs.writeFileSync(path.join(d2, "memoria.json"), JSON.stringify({ app: { hand: true } }));
  const s2 = new Store(d2, fakeLog());
  assert.deepEqual([s2.data.blocks, s2.data.pages, s2.data.app], [[], [], { hand: true }]);
  // um arquivo sem folhas abre sem folhas
  const d3 = tmpDir("memoria-store-");
  fs.writeFileSync(path.join(d3, "memoria.json"), JSON.stringify({ blocks: [{ id: "solto00001", name: "Solto", color: "lilas" }] }));
  const s3 = new Store(d3, fakeLog());
  assert.deepEqual(s3.data.pages, []);
  assert.deepEqual(s3.data.categories, []);
  // sem o arquivo: a casa nova, com o exemplo
  assert.deepEqual(new Store(tmpDir("memoria-store-"), fakeLog()).data.blocks.map((b) => b.name), ["Diário", "Rascunhos"]);
});

test("revisão: sem conseguir guardar o arquivo que não abre, nada é salvo por cima dele (e tenta de novo a cada vez)", () => {
  const dir = tmpDir("memoria-store-");
  fs.writeFileSync(path.join(dir, "memoria.json"), "{ estragado");
  fs.mkdirSync(path.join(dir, "versoes"));
  fs.writeFileSync(path.join(dir, "versoes", "memoria-20261101-100000-auto.json"), JSON.stringify({ ...home(), blocks: [], pages: [] }));
  const backup = fs.copyFileSync;
  const move = fs.renameSync;
  fs.copyFileSync = () => {
    throw Object.assign(new Error("sem permissão"), { code: "EACCES" });
  };
  fs.renameSync = (a, b) => {
    if (String(a).endsWith("memoria.json")) throw Object.assign(new Error("ocupado"), { code: "EBUSY" });
    return move(a, b);
  };
  let s;
  const log = fakeLog();
  try {
    s = new Store(dir, log);
    assert.match(log.of("warn")[0], /Não deu para guardar uma cópia dele: nada é salvo por cima\./);
    assert.match(log.of("error")[0], /^Não consegui salvar .*memoria\.json: o arquivo que não abre ainda não foi guardado\. Tento de novo a cada 30 segundos\.$/);
    s.saveBlock({ name: "Ana" });
    s.flush();
    assert.equal(fs.readFileSync(path.join(dir, "memoria.json"), "utf8"), "{ estragado", "o ruim continua lá, inteiro");
    assert.equal(s.version("teste", true), null, "nem vira versão");
  } finally {
    fs.copyFileSync = backup;
    fs.renameSync = move;
  }
  // deu para guardar: agora salva
  s.flush();
  assert.equal(s.timer, null);
  assert.deepEqual(files(dir), ["ilegivel", "memoria.json", "versoes", "voltou.json"]);
  assert.deepEqual(kept(dir).blocks.map((b) => b.name), ["Ana"]);
});

test("cada opção liga e desliga, e fica como está ao reabrir; os horários do dia também", () => {
  const { dir, store } = house((d) => Object.assign(d, { app: {} }));
  // [a opção, o que se guarda quando ela sai do de início]
  const options = [...["rooms_on", "equips_on", "bens_on", "gravar_on", "receita_on", "correria", "ai_off", "cats_off", "owners_off", "full_off"].map((k) => [k, true]), ["accent_daily", false], ["backup_auto", false]];
  const reopened = () => {
    store.flush();
    return new Store(dir, fakeLog()).data;
  };
  for (const [key, value] of options) {
    store.saveSettings({ app: { [key]: value } });
    assert.deepEqual([store.data.app, reopened().app], [{ [key]: value }, { [key]: value }], key);
    store.saveSettings({ app: { [key]: !value } });
    assert.deepEqual([store.data.app, reopened().app], [{}, {}], `${key} volta ao de início`);
  }
  store.saveSettings({ periods: { manha: "6:30", noite: "20:00" } });
  assert.deepEqual(reopened().periods, { manha: "06:30", tarde: "12:00", noite: "20:00" });
  refusal(() => store.saveSettings({ periods: { tarde: "25:00" } }), "horário inválido para tarde");
});

test("quem escreveu vai com a folha para o histórico, e só naquela hora, também quando a gravação é recusada", () => {
  const { store } = house();
  const wrote = [];
  store.onText = (page, before, who) => wrote.push([page.text, who]);
  const block = store.data.blocks[0].id;
  store.withAuthor("Ana", () => {
    store.savePage({ block, text: "da Ana" });
    store.withAuthor("Beto", () => store.savePage({ block, text: "do Beto" }));
    store.savePage({ block, text: "da Ana de novo" });
  });
  assert.throws(() => store.withAuthor("Ana", () => store.savePage({ block: "naoexiste01", text: "x" })));
  store.savePage({ block, text: "sem saber quem" });
  assert.deepEqual(wrote, [["da Ana", "Ana"], ["do Beto", "Beto"], ["da Ana de novo", "Ana"], ["sem saber quem", ""]]);
});

test("o bloco apagado com várias folhas volta com as marcas de cada uma", () => {
  const { store } = house();
  const { id: block } = store.saveBlock({ name: "Viagem" });
  const pages = ["Mala", "Passeios", "Contas"].map((text) => store.savePage({ block, text }).id);
  const now = new Date();
  const at = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}T00:00`;
  store.saveMarks(pages[0], at, ["Meias"]);
  store.saveMarks(pages[2], at, ["Hotel"]);
  store.saveMarks("pg000000002", at, ["Carvão"]); // de outro bloco
  store.deleteBlock(block);
  const marks = { [pages[0]]: { at, lines: ["Meias"] }, [pages[2]]: { at, lines: ["Hotel"] } };
  assert.deepEqual([store.restaurar(block).marks, Object.fromEntries(Object.entries(store.data.marks).filter(([id]) => pages.includes(id)))], [marks, marks]);
  assert.deepEqual(store.data.marks.pg000000002, { at, lines: ["Carvão"] }, "a do outro bloco continua marcada");
});

test("a casa nova guarda o exemplo já: aberta de novo, sem ninguém ter mexido, são os mesmos blocos e as mesmas opções de início", (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: new Date(2026, 11, 20, 9).getTime() });
  const dir = tmpDir("memoria-nova-");
  const first = new Store(dir, fakeLog());
  const before = structuredClone(first.data);
  assert.deepEqual([before.blocks.map((b) => b.name), before.app.owners_off], [["Diário", "Rascunhos"], true]);
  t.mock.timers.tick(1000);
  t.mock.timers.setTime(new Date(2026, 11, 21, 9).getTime());
  const again = new Store(dir, fakeLog()).data;
  assert.deepEqual([again.blocks, again.pages, again.app], [before.blocks, before.pages, before.app]);
});

test("a cor do app que não é mais da paleta e não tem uma perto sai do arquivo", () => {
  const { store } = house((d) => {
    d.app = { accent: "cor-que-nao-existe" };
  });
  assert.equal("accent" in store.data.app, false);
  clearTimeout(store.timer);
});

test("gravar: sem conseguir (o cartão falhou) avisa no log e não derruba o app", () => {
  const { store, log } = house();
  store.banco._together = () => {
    throw Object.assign(new Error("EIO: de mentira"), { code: "EIO" });
  };
  store.flush({ version: false });
  assert.match(log.of("error").at(-1), /^Não consegui salvar .*memoria\.db: EIO/);
  clearTimeout(store.timer);
});

test("revisão: uma pasta no lugar do memoria.json (não abre, nem dá para copiar) é movida para o lado", () => {
  const dir = tmpDir("memoria-store-");
  fs.mkdirSync(path.join(dir, "memoria.json"));
  fs.writeFileSync(path.join(dir, "memoria.json", "dentro.txt"), "da Ana");
  fs.mkdirSync(path.join(dir, "versoes"));
  fs.writeFileSync(path.join(dir, "versoes", "memoria-20261101-100000-auto.json"), JSON.stringify(home()));
  const log = fakeLog();
  const s = new Store(dir, log);
  assert.match(log.of("warn")[0], /^Não consegui ler .*memoria\.json: .*Ele ficou guardado em memoria\.json\.ilegivel-/);
  assert.equal(s.data.blocks.length, 4);
  assert.deepEqual(files(dir), ["ilegivel", "memoria.db", "versoes", "voltou.json"]);
  const stored = fs.readdirSync(dir).find((f) => f.startsWith("memoria.json.ilegivel-"));
  assert.equal(fs.readFileSync(path.join(dir, stored, "dentro.txt"), "utf8"), "da Ana");
});

test("versões anteriores: ficam as 3 automáticas e as 3 de antes (o PADROES.md); sem a pasta, avisa e segue", () => {
  const { dir, store, log } = house();
  store.flush({ version: false });
  const vdir = path.join(dir, "versoes");
  fs.mkdirSync(vdir);
  for (let i = 0; i < 62; i++) fs.writeFileSync(path.join(vdir, `memoria-20200101-${String(i).padStart(6, "0")}-auto.json`), "{}");
  for (const [i, m] of ["antes-de-apagar", "antes-de-importar", "antes-de-restaurar", "antes-de-importar"].entries()) {
    fs.writeFileSync(path.join(vdir, `memoria-2020010${i + 2}-120000-${m}.json`), "{}");
  }
  const name = store.version("teste", true);
  const everyOne = fs.readdirSync(vdir).sort();
  const autos = everyOne.filter((f) => f.endsWith("-auto.json"));
  assert.deepEqual(autos, ["memoria-20200101-000059-auto.json", "memoria-20200101-000060-auto.json", "memoria-20200101-000061-auto.json"],
    "das automáticas, as 3 mais novas");
  assert.deepEqual(everyOne.filter((f) => !f.endsWith("-auto.json")),
    ["memoria-20200104-120000-antes-de-restaurar.json", "memoria-20200105-120000-antes-de-importar.json", name],
    "das de antes, as 3 mais novas; a nova entra");
  store.lastVersion = 0;
  const auto = store.version("auto");
  const after = fs.readdirSync(vdir).sort();
  assert.ok(after.includes(auto));
  assert.equal(after.filter((f) => !f.endsWith("-auto.json")).length, 3, "uma automática nunca tira a de antes");
  assert.equal(after.filter((f) => f.endsWith("-auto.json")).length, 3);
  assert.equal(store.version("auto"), null, "menos de 10 minutos depois: nada");

  const another = house();
  fs.writeFileSync(path.join(another.dir, "versoes"), "um arquivo no lugar da pasta");
  another.store.flush({ version: false });
  assert.equal(another.store.version("teste", true), null);
  assert.match(another.log.of("warn").at(-1), /^Não consegui guardar uma versão: /);
  assert.deepEqual(log.of("error"), []);
});
