// O histórico dos Gráficos (data/history.js): as folhas escritas por dia e pessoa, os blocos usados no Agora e desde quando cada item das caixas
// de marcar está aberto. Uma casa inventada (Ana e Beto), o relógio dos testes.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { History, EDITIONS, CHECKS } from "../rootfs/app/data/history.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { Store } from "../rootfs/app/data/store.js";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { fakeLog, stashes, kept as read, tmpDir } from "./_helpers.mjs";

const DAY = 86400000;
const T0 = new Date(2026, 11, 8, 10, 0).getTime();
const folder = () => tmpDir("memoria-hist-");
const log = () => {
  const l = { avisos: [], warn: (m) => l.avisos.push(m), info() {}, error: (m) => l.avisos.push(m) };
  return l;
};
const clock = (t) => {
  const r = { t, agora: () => r.t };
  return r;
};
const newItem = (dir, l, r) => new History(appDatabase(dir, fakeLog()), l, { agora: r.agora });

test("1.104.0: as folhas escritas por dia, bloco e pessoa (cada folha uma vez por dia e pessoa)", () => {
  const dir = folder();
  const r = clock(T0);
  const h = newItem(dir, log(), r);
  const p = { id: "p1", block: "b1", text: "Feira" };
  h.wroteOut(p, null, "Ana");
  h.wroteOut({ ...p, text: "Feira\nbanana" }, { text: "Feira", updated: T0 }, "Ana");
  h.wroteOut({ ...p, text: "Feira\nbanana\nmaçã" }, { text: "Feira\nbanana", updated: T0 }, "Beto");
  h.wroteOut({ id: "p2", block: "b1", text: "  " }, null, "Ana"); // em branco: não conta
  h.wroteOut({ id: "p3", block: "b2", text: "Outra" }, null, ""); // sem saber quem
  h.wroteOut(null, null, "Ana");
  h.wroteOut({ id: "p4", block: "b2", text: "x" }, null, "A|na  Paula");
  r.t += DAY;
  h.wroteOut({ ...p, text: "Feira de sábado" }, { text: "Feira\nbanana\nmaçã", updated: T0 }, "Ana");
  const e = h.estado();
  assert.equal(e.desde, "2026-12-08");
  assert.deepEqual(e.edicoes, [
    ["2026-12-08", "b1", "Ana", 1],
    ["2026-12-08", "b1", "Beto", 1],
    ["2026-12-08", "b2", "", 1],
    ["2026-12-08", "b2", "A na Paula", 1],
    ["2026-12-09", "b1", "Ana", 1],
  ]);
  h.didMark("b5");
  h.didMark("b5");
  h.didMark("");
  assert.deepEqual(h.estado().marcas, [["2026-12-09", "b5"]]);
  // grava meio segundo depois, ou agora (ao sair)
  h.gravar();
  const ed = read(dir, EDITIONS);
  assert.deepEqual(Object.keys(ed.dias), ["2026-12-08", "2026-12-09"]);
  assert.equal(ed.dias["2026-12-08"]["b1|Ana"], 1);
  // abre de novo com o que gravou, e a mesma folha no mesmo dia não conta de novo
  const h2 = newItem(dir, log(), r);
  h2.wroteOut({ ...p, text: "Feira de domingo" }, { text: "Feira de sábado", updated: T0 + DAY }, "Ana");
  assert.equal(h2.estado().edicoes.at(-1)[3], 1);
  h2.gravar();
  h2.gravar(); // nada mudou: nada a gravar
});

test("1.104.0: as caixas de marcar: o item novo, o que vira ☑, o que volta a abrir e o que sai da folha", () => {
  const dir = folder();
  const r = clock(T0);
  const h = newItem(dir, log(), r);
  const k = (t) => itemKey("p1", t);
  h.wroteOut({ id: "p1", block: "b1", text: "☐ Pão\n☐ Leite\n☑ Café" }, null, "Ana");
  assert.deepEqual(h.estado().checks, { [k("Pão")]: ["2026-12-08"], [k("Leite")]: ["2026-12-08"] });
  r.t += 3 * DAY;
  // o Pão foi feito, o Leite saiu, a Manteiga é nova
  h.wroteOut({ id: "p1", block: "b1", text: "☑ Pão\n☐ Manteiga\n☑ Café" }, { text: "☐ Pão\n☐ Leite\n☑ Café", updated: T0 }, "Ana");
  assert.deepEqual(h.estado().checks, { [k("Pão")]: ["2026-12-08", "2026-12-11"], [k("Manteiga")]: ["2026-12-11"] });
  // o Pão volta a abrir no mesmo dia, um engano (desde quando abriu a primeira vez); a folha muda de bloco
  h.wroteOut({ id: "p1", block: "b2", text: "☐ Pão\n☐ Manteiga" }, { text: "☑ Pão\n☐ Manteiga\n☑ Café", updated: T0 }, "Ana");
  assert.deepEqual(h.estado().checks, { [k("Pão")]: ["2026-12-08"], [k("Manteiga")]: ["2026-12-11"] });
  assert.equal(h.ck.itens[k("Manteiga")].b, "b2");
  // um item aberto de antes do registro, feito agora: desde a última mudança da folha
  h.wroteOut({ id: "p9", block: "b1", text: "☑ Velho\n☐ Antigo" }, { text: "☐ Velho\n☐ Antigo", updated: T0 - 40 * DAY }, "");
  assert.deepEqual(h.estado().checks[itemKey("p9", "Velho")], ["2026-10-29", "2026-12-11"]);
  assert.deepEqual(h.estado().checks[itemKey("p9", "Antigo")], ["2026-10-29"]);
  // feito duas vezes: o dia da primeira fica
  r.t += DAY;
  h.wroteOut({ id: "p9", block: "b1", text: "☑ Velho\n☐ Antigo\nmais" }, { text: "☑ Velho\n☐ Antigo", updated: T0 }, "");
  assert.deepEqual(h.estado().checks[itemKey("p9", "Velho")], ["2026-10-29", "2026-12-11"]);
  // um item de antes do registro que sai da folha: não há o que tirar, e os outros seguem
  h.wroteOut({ id: "p9", block: "b1", text: "☐ Antigo" }, { text: "☐ Nunca visto\n☐ Antigo", updated: T0 }, "");
  assert.deepEqual([h.estado().checks[itemKey("p9", "Nunca visto")], h.estado().checks[itemKey("p9", "Antigo")]], [undefined, ["2026-10-29"]]);
  h.gravar();
  const ck = read(dir, CHECKS);
  assert.equal(ck.versao, 1);
  assert.doesNotMatch(JSON.stringify(ck), /Pão|Manteiga|Velho/, "o texto dos itens não vai junto");
});

test("a lista da semana usada de novo: o item desmarcado noutro dia está aberto desde esse dia", () => {
  const r = clock(T0);
  const h = newItem(folder(), log(), r);
  const write = (text, before) => h.wroteOut({ id: "p1", block: "b1", text }, before && { text: before, updated: r.t }, "Ana");
  write("☐ Leite");
  r.t += 2 * DAY;
  write("☑ Leite", "☐ Leite");
  r.t += 40 * DAY;
  write("☐ Leite", "☑ Leite");
  assert.deepEqual(h.estado().checks[itemKey("p1", "Leite")], ["2027-01-19"]);
});

test("1.104.0: semear ao abrir, podar os 400 dias, começar do zero e um arquivo que não abre", () => {
  const dir = folder();
  const r = clock(T0);
  const l = log();
  fs.writeFileSync(path.join(dir, `${EDITIONS}.json`), "{não é json");
  fs.writeFileSync(path.join(dir, `${CHECKS}.json`), JSON.stringify({ versao: 1, desde: "2025-01-01", itens: { "p1:zz": { b: "b1", d: "2025-01-01" }, feito: { b: "b1", d: "2025-01-01", f: "2025-02-01" }, ruim: { d: "ontem" }, nada: null } }));
  const h = newItem(dir, l, r);
  assert.deepEqual([l.avisos, h.estado().edicoes], [[], []], "o que não abre fica em antes-do-sqlite, e este recomeça");
  assert.equal(h.estado().desde, "2025-01-01", "o mais antigo dos dois");
  h.seed({
    pages: [
      { id: "p1", block: "b1", text: "☐ Um\n☑ Dois", updated: T0 - 10 * DAY },
      { id: "p2", block: "b1", text: "☐ Sem data" },
    ],
  });
  const c = h.estado().checks;
  assert.deepEqual(c[itemKey("p1", "Um")], ["2026-11-28"]);
  assert.deepEqual(c[itemKey("p2", "Sem data")], ["2026-12-08"]);
  assert.equal(c["p1:zz"], undefined, "o aberto que não está mais na folha sai");
  assert.deepEqual(c.feito, ["2025-01-01", "2025-02-01"], "o feito fica");
  assert.equal(c.ruim, undefined);
  h.seed({ pages: [{ id: "p1", block: "b1", text: "☐ Um", updated: T0 }] });
  assert.deepEqual(h.estado().checks[itemKey("p1", "Um")], ["2026-11-28"], "já estava: fica a primeira vez");
  h.seed(null);
  // com o prazo de 400 dias, os mais velhos saem ao gravar
  h.options = () => ({ historico_dias: 400 });
  h.ed.dias["2025-01-01"] = { "b1|Ana": 1 };
  h.ed.dias.lixo = {};
  h.ed.marcas["2025-01-01"] = ["b1"];
  h.ed.marcas["2026-12-08"] = "não é lista";
  h.didMark("b2");
  h.gravar();
  assert.deepEqual(Object.keys(read(dir, EDITIONS).dias), []);
  assert.deepEqual(Object.keys(read(dir, EDITIONS).marcas), ["2026-12-08"]);
  assert.equal(read(dir, CHECKS).itens.feito, undefined, `o feito de mais de 400 dias sai`);
  // com o Sempre, nada sai
  h.options = () => ({});
  h.ed.dias["2016-01-01"] = { "b1|Ana": 1 };
  h._dirty(EDITIONS);
  h.gravar();
  assert.deepEqual(Object.keys(read(dir, EDITIONS).dias), ["2016-01-01"]);
  // começar do zero
  h.wroteOut({ id: "p5", block: "b1", text: "x" }, null, "Ana");
  h.zerar();
  assert.deepEqual(h.estado(), { desde: "2026-12-08", edicoes: [], marcas: [], checks: {}, so: {}, donos: {} });
  h.gravar();
  // não dá para gravar (o disco cheio): só o aviso, e fica para a próxima vez
  const { gravar: write } = h.banco;
  h.banco.gravar = () => {
    throw new Error("ENOSPC");
  };
  h.didMark("b1");
  h.gravar();
  assert.match(l.avisos.at(-1), /Não consegui gravar historico_edicoes: ENOSPC/);
  h.banco.gravar = write;
  h.gravar();
  assert.deepEqual(read(dir, EDITIONS).marcas, { "2026-12-08": ["b1"] });
  // o arquivo sem as chaves de agora (de outra versão)
  stashes(dir, EDITIONS, { desde: "2026-01-01", dias: { "2026-01-02": { semPessoa: 2 } }, vistos: { dia: "x", lista: [1, "a"] } });
  const stale = newItem(dir, log(), r);
  assert.deepEqual(stale.estado().edicoes, [["2026-01-02", "semPessoa", "", 2]]);
  assert.deepEqual(stale.ed.vistos, { dia: "", lista: ["a"] });
});

test("1.104.0: o Store avisa o histórico de cada folha escrita (com quem escreveu) e de cada marca do Agora", () => {
  const dir = folder();
  const l = log();
  const store = new Store(dir, l);
  const seen = [];
  store.onText = (p, before, who) => seen.push([p.text, before && before.text, who]);
  store.onMark = (b) => seen.push(["marca", b]);
  const b = store.saveBlock({ name: "Feira" });
  const p = store.withAuthor("Ana", () => store.savePage({ block: b.id, text: "☐ Pão" }));
  store.savePage({ id: p.id, times: ["08:00"] }); // só o horário: não é escrita
  store.withAuthor("Beto", () => store.savePage({ id: p.id, text: "☑ Pão" }));
  assert.equal(store.autor, "", "volta ao de antes");
  store.saveMarks(p.id, "2026-12-08T08:00", ["Pão"]);
  store.saveMarks(p.id, "2026-12-08T08:00", []);
  assert.deepEqual(seen, [["☐ Pão", null, "Ana"], ["☑ Pão", "☐ Pão", "Beto"], ["marca", b.id]]);
  // um erro no histórico não derruba quem salvou
  store.onText = () => {
    throw new Error("disco cheio");
  };
  assert.equal(store.savePage({ id: p.id, text: "outra" }).text, "outra");
  assert.match(l.avisos.at(-1), /Histórico: disco cheio/);
  assert.throws(() => store.withAuthor("Ana", () => store.savePage({ block: "nada", text: "x" })), /bloco não existe/);
  assert.equal(store.autor, "");
  store.flush();
});
