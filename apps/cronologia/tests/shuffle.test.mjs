// Cem ordens sorteadas (a semente é fixa) na casa inventada, com o Home Assistant caindo, demorando ou recusando no meio: criar, editar, Feito,
// Desfazer, Refazer, Pular, mudar de dia e de calendário, apagar. As ordens chegam de duas janelas, a que sabe do evento de agora e a que ainda o
// chama pelo uid de antes. No fim, e a cada ordem, cada item está uma vez só, no calendário certo, com os anexos e as marcações dele.
import { ymd, addDaysYmd } from "./helpers.mjs";
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { buildDescription } from "../rootfs/app/services/kinds.js";

const CALS = ["calendar.casa", "calendar.remedios"];
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(64)]);
const SORT_ORDERS = 100;
const HOW = ["cai", "cai_depois", "demora", "recusa"];
afterEach(() => mock.timers.reset());

/** Números sempre iguais para a mesma semente (mulberry32). */
function raffle(s) {
  const r = () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const n = (x) => Math.floor(r() * x);
  return { n, um: (l) => l[n(l.length)], isValid: (p) => r() < p };
}

const KINDS = {
  compromisso: { hora: 15 },
  conta: { anexo: "conta", k: { kind: "conta", value: 50 } },
  mensal: { anexo: "conta", rrule: "FREQ=MONTHLY", k: { kind: "conta", value: 80 } },
  remedio: { anexo: "remedio", hora: 8, rrule: "FREQ=DAILY", k: { kind: "remedio", dose: "1", alert: true } },
  semanal: { hora: 9, rrule: "FREQ=WEEKLY", k: { kind: "rotina", points: 5 } },
  volta: { k: { kind: "rotina", points: 10, after: { n: 2, unit: "dias" } } },
  manutencao: { anexo: "manutencao", k: { kind: "manutencao", points: 30, every: { n: 2, unit: "meses" } } },
};

async function run(google, seed) {
  mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 2, 10).getTime() });
  const home = liveHome({ google, cals: CALS });
  const { n, um: one, isValid } = raffle(seed);
  const items = [];
  const doneList = {};
  let accountText = "";
  const today = () => ymd(new Date());
  const as = (d, h, m = 0) => new Date(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10), h, m).toISOString();
  /** O evento de um item, com o número dele nas observações: é por ele que o teste o acha. */
  const event = (i) => {
    const t = KINDS[i.tipo];
    const note = `Nº ${i.n}.`;
    return {
      summary: i.nome,
      ...(t.hora ? { start: as(i.dia, t.hora, i.minuto), end: as(i.dia, t.hora + 1, i.minuto) } : { start: i.dia, end: addDaysYmd(i.dia, 1) }),
      // (a mesma rotina da mesma pessoa em outro cômodo é outra; sem nada diferente, seria uma cópia)
      description: t.k ? buildDescription({ ...t.k, who: i.quem, notes: note, ...(t.k.points ? { rooms: [`Quarto ${i.n}`] } : {}), ...(i.tipo === "volta" || i.tipo === "manutencao" ? { history: i.feitoEm || [] } : {}) }) : note,
      ...(t.rrule ? { rrule: t.rrule } : {}),
    };
  };
  const doItem = (i) => CALS.flatMap((cal) => home.eventos(cal).filter((e) => e.description.includes(`Nº ${i.n}.`)).map((e) => ({ cal, e })));
  /** O que a janela tem dele: a vez de agora ou, na que não releu, a de antes. */
  const dialog = (i) => {
    const { cal, e } = doItem(i)[0];
    const raw = home.home.tracked.get(cal).events.filter((x) => x.uid === e.uid).sort((a, b) => Math.abs(Date.parse(a.start) - Date.now()) - Math.abs(Date.parse(b.start) - Date.now()))[0];
    const occasion = { cal, uid: e.uid, raw, key: home.chave(raw, cal) };
    const stale = i.vista && i.vista.uid !== occasion.uid && isValid(0.5) ? i.vista : null;
    i.vista = occasion;
    return stale && stale.raw.start === raw.start ? stale : occasion;
  };
  const aliveItems = (f = () => true) => items.filter((i) => i.vivo && f(i));
  /** A vez mais perto de agora já está marcada (a série que só começa daqui a dias)? Marcar outra vez seria desmarcar. */
  const isMarked = (i, v) => i.feitos.some((f) => home.home.trocas.chave(f.key) === home.home.trocas.chave(v.key));
  const checks = (when) => {
    assert.deepEqual(home.store.data.trocas, [], `${when}: nada pela metade`);
    let files = 0;
    for (const i of items) {
      const la = doItem(i);
      assert.equal(la.length, i.vivo ? 1 : 0, `${when}: o nº ${i.n} (${i.tipo}) está ${la.length} vezes`);
      if (!i.vivo) continue;
      const [{ cal, e }] = la;
      assert.deepEqual([cal, e.summary], [i.cal, i.nome], `${when}: o nº ${i.n}`);
      assert.deepEqual(home.arquivos.lista(`${cal}|${e.uid}`).map((a) => a.id).sort(), [...i.anexos].sort(), `${when}: os anexos do nº ${i.n} (${i.tipo})`);
      files += i.anexos.length;
      for (const f of i.feitos) {
        // (a rotina feita antes da hora, que volta no mesmo dia: a marcação de antes fica com o dia dela na chave)
        const key = Object.keys(home.store.data.checks).find((k) => k.startsWith(`${cal}|${e.uid}|${f.dia}|`)) || home.home.trocas.chave(f.key);
        const c = home.store.data.checks[key];
        assert.ok(c, `${when}: a marcação do nº ${i.n} (${i.tipo}): ${f.key} → ${key}`);
        assert.ok(key.includes(`${cal}|${e.uid}`), `${when}: a marcação do nº ${i.n} é do evento de agora: ${key}`);
        const p = home.store.pointsByKey(key);
        assert.deepEqual([!!c.skipped, p ? [p.who, p.points] : null], [!!f.pulou, f.pontos ? [f.quem, f.pontos] : null], `${when}: os pontos do nº ${i.n} (${i.tipo})`);
      }
    }
    const done = items.filter((i) => i.vivo || i.feitos.length).flatMap((i) => i.feitos);
    assert.equal(Object.keys(home.store.data.checks).length, done.length, `${when}: as marcações, uma por vez feita`);
    assert.equal(home.store.data.score.entries.length, done.filter((f) => f.pontos).length, `${when}: os pontos não dobram`);
    assert.ok(Object.values(home.arquivos.contagens()).reduce((a, b) => a + b, 0) >= files);
  };

  const sortOrders = {
    criar: () => {
      const i = { n: items.length + 1, tipo: one(Object.keys(KINDS)), cal: one(CALS), quem: one(["Ana", "Beto"]), dia: addDaysYmd(today(), n(5)), minuto: 0, vivo: true, anexos: [], feitos: [] };
      i.nome = one(["Luz", "Cama", "Filtro"]); // nomes que se repetem, em pessoas e tipos diferentes
      const request = `janela-${i.n}`;
      const ev = event(i);
      return { i, faz: (again) => home.home.trocas.criar(i.cal, ev, request, again), foi: () => items.push(i), insiste: true };
    },
    editar: () => {
      const i = one(aliveItems());
      const v = dialog(i);
      // (onde o calendário deixa mudar, a série que muda de hora muda no lugar, e a vez marcada fica com a hora de antes)
      const after = { ...i, nome: `${i.nome.split(" ")[0]} ${n(90)}`, minuto: KINDS[i.tipo].hora && (google || !KINDS[i.tipo].rrule) ? n(50) : i.minuto };
      if (isValid(0.4) && !KINDS[i.tipo].rrule) after.dia = addDaysYmd(today(), 1 + n(6));
      if (isValid(0.4)) after.cal = one(CALS);
      return { i, faz: () => change(i, v, after), foi: () => Object.assign(i, { nome: after.nome, minuto: after.minuto, dia: after.dia, cal: after.cal }), insiste: true };
    },
    feito: () => {
      const i = one(aliveItems((x) => KINDS[x.tipo].k && !x.feitos.some((f) => f.dia === today())));
      if (!i) return null;
      const v = dialog(i);
      if (isMarked(i, v)) return null;
      const who = one(["Ana", "Beto"]);
      const pointList = KINDS[i.tipo].k.points || 0;
      if (i.tipo === "manutencao") {
        const f = { key: `maint|${v.cal}|${v.uid}|${today()}`, vez: v, quem: who, pontos: pointList, dia: today(), era: i.dia, manut: true };
        return { i, faz: () => home.home.maintDone(v.cal, v.uid, "App", who), foi: () => advances(i, f) };
      }
      const f = { key: v.key, vez: v, quem: who, pontos: pointList, dia: today(), era: i.dia, uid: v.uid };
      return { i, faz: () => home.home.check(v.key, true, "App", KINDS[i.tipo].k.kind, who), foi: () => advances(i, f) };
    },
    pular: () => {
      const i = one(aliveItems((x) => ["remedio", "semanal", "volta"].includes(x.tipo) && !x.feitos.some((f) => f.dia === today())));
      if (!i) return null;
      const v = dialog(i);
      if (isMarked(i, v)) return null;
      const f = { key: v.key, vez: v, quem: "", pontos: 0, dia: today(), era: i.dia, pulou: true };
      return { i, faz: () => home.home.skip(v.key, "App"), foi: () => advances(i, f) };
    },
    desfazer: () => {
      const i = one(aliveItems((x) => x.feitos.some((f) => f.dia === today())));
      if (!i) return null;
      const f = i.feitos.at(-1);
      return { i, faz: () => home.home.check(f.key, false, "App", KINDS[i.tipo].k.kind), foi: () => goesWrong(i, f) };
    },
    refazer: () => {
      const i = one(aliveItems((x) => x.desfeito && x.desfeito.dia === today() && !x.feitos.some((f) => f.dia === today()) && !x.desfeito.pulou));
      if (!i) return null;
      const f = i.desfeito;
      const does = () => (f.manut ? home.home.maintDone(f.vez.cal, f.vez.uid, "App", f.quem) : home.home.check(f.key, true, "App", KINDS[i.tipo].k.kind, f.quem));
      return { i, faz: does, foi: () => advances(i, { ...f, era: i.dia }) };
    },
    amanha: () => {
      const i = one(aliveItems((x) => ["volta", "manutencao"].includes(x.tipo) && x.dia <= today()));
      if (!i) return null;
      const v = dialog(i);
      return { i, faz: () => home.home.toTomorrow(v.cal, v.uid), foi: () => Object.assign(i, { dia: addDaysYmd(today(), 1), desfeito: null }) }; // (o aviso dele toma o lugar do que tinha o Refazer)
    },
    anexar: () => {
      const i = one(aliveItems((x) => KINDS[x.tipo].anexo && x.anexos.length < 3));
      if (!i) return null;
      const v = dialog(i);
      return { i, faz: async () => home.arquivos.adicionar(home.home.trocas.chave(`${v.cal}|${v.uid}`), { tipo: KINDS[i.tipo].anexo, nome: "a.pdf", buf: PDF }).id, foi: (id) => i.anexos.push(id) };
    },
    apagar: () => {
      const i = one(aliveItems());
      const v = dialog(i);
      return { i, faz: () => home.home.trocas.mudar({ cal: v.cal, uid: v.uid }), foi: () => Object.assign(i, { vivo: false }), insiste: true };
    },
  };
  /** O Salvar da janela: o Google recomeça a série neste dia; o que deixa mudar muda a série toda. */
  function change(i, v, after) {
    const series = KINDS[i.tipo].rrule;
    const day = series ? ymd(new Date(google || after.cal !== i.cal ? v.raw.start : home.eventos(i.cal).find((e) => e.uid === doItem(i)[0].e.uid).start)) : after.dia;
    return home.home.trocas.mudar({ cal: v.cal, uid: v.uid, para: after.cal, raw: v.raw, event: event({ ...after, dia: day }) });
  }
  function advances(i, f) {
    i.feitos.push(f);
    i.desfeito = null;
    if (i.tipo === "volta") i.dia = addDaysYmd(f.pulou ? [i.dia, today()].sort().pop() : today(), 2);
    if (["volta", "manutencao"].includes(i.tipo)) {
      f.feitoEm = i.feitoEm || [];
      if (!f.pulou) i.feitoEm = [today(), ...f.feitoEm];
      i.dia = ymd(new Date(`${String(doItem(i)[0].e.start).length > 10 ? ymd(new Date(doItem(i)[0].e.start)) : doItem(i)[0].e.start}T00:00:00`));
    }
  }
  function goesWrong(i, f) {
    i.feitos.pop();
    i.desfeito = f;
    if (["volta", "manutencao"].includes(i.tipo)) Object.assign(i, { dia: f.era, feitoEm: f.feitoEm });
  }

  const WEIGHT = ["criar", "criar", "editar", "editar", "editar", "feito", "feito", "feito", "desfazer", "refazer", "pular", "amanha", "anexar", "anexar", "apagar"];
  for (let q = 0, step = 0; q < SORT_ORDERS; step++) {
    if (step % 12 === 11) mock.timers.setTime(Date.now() + 86400000);
    const name = aliveItems().length < 4 ? "criar" : one(WEIGHT);
    home.sincroniza();
    const o = sortOrders[name]();
    if (!o) continue;
    q++;
    doneList[name] = (doneList[name] || 0) + 1;
    const falls = isValid(0.4) ? { qual: home.mandadas.length + 1 + n(2), como: one(HOW) } : null;
    home.falhar = (_, m) => (falls && m === falls.qual ? falls.como : undefined);
    accountText = `semente ${seed}, ordem ${q}: ${name} o nº ${o.i.n} (${o.i.tipo})${falls ? `, ${falls.como} na ${falls.qual - home.mandadas.length}ª` : ""}`;
    if (process.env.ACASO_VER) console.log(accountText);
    let [error, came] = [null, null];
    const send = async (again) => o.faz(again);
    await send(false).then((r) => (came = r), (e) => (error = e));
    home.falhar = () => {};
    if (isValid(0.3)) home.abre(); // o app também reinicia
    mock.timers.setTime(Date.now() + 1000);
    await home.volta();
    // a pessoa lê o erro e toca de novo no que o app não prometeu terminar
    if (error && error.code !== "termina" && error.code !== "failed" && o.insiste) await send(true).then((r) => ((came = r), (error = null)), (e) => (error = /not found/i.test(e.message) ? null : e));
    home.sincroniza();
    if (!error || error.code === "termina") o.foi(came);
    if (process.env.ACASO_VER) console.log(error && error.message, JSON.stringify(o.i), JSON.stringify(home.store.data.score.entries.map((e) => [e.key, e.who])), JSON.stringify(home.store.data.caminho.map((c) => [c.de, c.para, c.vezes])));
    checks(accountText);
  }
  return { feitas: doneList, itens: items };
}

describe("cem ordens sorteadas, com o Home Assistant caindo no meio", () => {
  for (const [name, google] of [["no calendário do Google (só cria e apaga)", true], ["no calendário que também muda", false]]) {
    it(name, async () => {
      const { feitas: doneList } = await run(google, 1222);
      assert.ok(Object.keys(doneList).length >= 9, `todas as ordens saíram: ${JSON.stringify(doneList)}`);
    });
  }
});
export { run };
