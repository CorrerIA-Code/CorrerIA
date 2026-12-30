// Os números dos Gráficos e do Relatório dos três apps em Node, que na demonstração não têm servidor: as contas de verdade de cada app, com uma casa
// inventada. Quem chama é o tools/manual_shots.py; a saída é um JSON: o que cada tela pediria ao servidor.
import { daysSummary, sumDays } from "../apps/cronologia/rootfs/app/data/history.js";
import { toIsoDay } from "../apps/cronologia/rootfs/app/shared/dates.js";
import { cronologiaReportData, rangeFromKey } from "../apps/cronologia/rootfs/app/reports/report.js";
import { occurrenceKey } from "../apps/cronologia/rootfs/app/services/kinds.js";
import { pendingIssues, reportHtml as resolviaHtml } from "../apps/resolvia/rootfs/app/reports/report.js";
import { trends } from "../apps/resolvia/rootfs/app/services/trends.js";
import { annotations, reportHtml as memoriaHtml } from "../apps/memoria/rootfs/app/reports/report.js";

const DAY = 86400000;
const now = Date.now();
const today = toIsoDay(new Date(now));
const no = (day, time) => new Date(`${day}T${time}:00`).toISOString();

function cronologia() {
  const home = [], medicines = [], personal = [], checks = {}, entries = [];
  const brand = (cal, ev, day, time) => { checks[occurrenceKey(cal, ev)] = { at: new Date(`${day}T${time}:00`).getTime() }; };
  const routineList = [["Lavar a louça", 10, 1], ["Regar as plantas", 5, 2], ["Tirar o lixo", 10, 3], ["Limpar a caixa de areia", 15, 3]];
  for (let k = 45; k >= 0; k--) {
    const day = sumDays(today, -k);
    for (const [name, time, who] of [["Vitamina D", "09:00", "Ana"], ["Ômega 3", "15:00", "Beto"]]) {
      const ev = { uid: `${name}-${day}`, start: no(day, time), end: no(day, time), summary: name, description: `#remédio\nDose: 1 cápsula\nQuem toma: ${who}` };
      medicines.push(ev);
      if ((k * 7 + name.length) % 9 > (k > 20 ? 1 : 0)) brand("calendar.remedios", ev, day, k % 6 ? time : "20:00");
    }
    routineList.forEach(([name, pointList, each], i) => {
      if (k % each) return;
      const who = (k + i) % 3 ? "Ana" : "Beto";
      const ev = { uid: `${name}-${day}`, start: day, end: sumDays(day, 1), all_day: true, summary: name, description: `#rotina\nQuem faz: ${who}\nPontos: ${pointList}` };
      home.push(ev);
      if ((k * 5 + i) % 7 > (k > 20 ? 2 : 0) && k) {
        brand("calendar.casa", ev, day, "18:00");
        entries.push({ key: `x|${day}|${who}|${name}`, at: no(day, "18:00"), who: who, points: pointList, title: name, kind: "rotina" });
      }
    });
    if (k % 7 === 2) personal.push({ uid: `p-${day}`, start: no(day, "09:00"), end: no(day, "10:00"), summary: "Pilates", location: "Studio Corpo Leve" });
    if (k % 15 === 4) personal.push({ uid: `d-${day}`, start: no(day, "15:00"), end: no(day, "16:00"), summary: "Dentista", location: "Clínica Sorriso" });
  }
  const calendars = [
    { entity_id: "calendar.casa", name: "Casa", color: "turquesa", events: home },
    { entity_id: "calendar.pessoal", name: "Pessoal", color: "lilas", events: personal },
    { entity_id: "calendar.remedios", name: "Remédios", color: "coral", events: medicines },
  ];
  const yesterday = sumDays(today, -1), since = sumDays(today, -45);
  const days = daysSummary({ calendars, checks, desde: since, ate: yesterday });
  const historyLog = { versao: 1, desde: since, fechado: yesterday, dias: days, meses: {} };
  const data = (dateRange) => {
    const r = rangeFromKey(dateRange, new Date(now), {});
    const ofPeriod = calendars.map((c) => ({ ...c, events: c.events.filter((e) => String(e.start).slice(0, 10) >= r.startYmd) }));
    return { ...cronologiaReportData({ calendars: ofPeriod, checks, score: { entries }, scoreOn: true, startYmd: r.startYmd, endYmd: r.endYmd, dias: r.dias, historico: historyLog, hoje: today }), periodoLabel: r.label };
  };
  return { "30d": data("30d"), mes: data("mes") };
}

function resolvia() {
  const IDS = ["todo.casa", "todo.compras", "todo.tarefas"];
  const days = {}, doneList = [];
  for (let k = 39; k >= 0; k--) {
    const home = 9 + Math.round(2 * Math.sin(k / 5)) - (k < 10 ? 2 : 0), delay = k < 5 ? 1 : k < 12 ? 2 : k < 20 ? 4 : k < 30 ? 3 : 2;
    days[sumDays(today, -k)] = {
      l: { "todo.casa": { p: home, a: delay, c: 1 + (k % 2), f: 1 + (k % 3 ? 1 : 0) }, "todo.compras": { p: 4 + (k % 3), a: 0, c: k % 2, f: k % 2 }, "todo.tarefas": { p: 12 + (k % 4), a: 0, c: k % 3 ? 0 : 1, f: k % 4 ? 0 : 1 } },
      q: {},
    };
    doneList.push({ em: now - k * DAY - 3600000, l: "todo.casa", u: `a${k}`, q: k % 3 ? "Ana" : "Beto" });
    if (k % 3 === 0) doneList.push({ em: now - k * DAY - 7200000, l: "todo.casa", u: "r", r: "rg1", n: "Regar as plantas da varanda", ok: k % 9 !== 0 });
    if (k % 7 === 0) doneList.push({ em: now - k * DAY - 5400000, l: "todo.casa", u: "s", r: "rg2", n: "Trocar roupa de cama", ok: true });
  }
  const staleItems = (n, step) => Object.fromEntries(Array.from({ length: n }, (_, i) => [`i${i}`, now - (i * step + 1) * DAY]));
  const hist = trends({ hist: { inicio: sumDays(today, -39), dias: days, feitas: doneList }, idades: { "todo.casa": staleItems(9, 6), "todo.compras": staleItems(4, 2), "todo.tarefas": staleItems(12, 5) }, idadesInicio: now - 120 * DAY, ids: IDS, now: now });
  const item = (summary, dueDate, more = {}) => ({ uid: summary, summary, status: "needs_action", ...(dueDate === null ? {} : { due: sumDays(today, dueDate) }), ...more });
  const lists = [["todo.casa", "Casa", "#ff5a4f"], ["todo.compras", "Lista de compras", "#ff9f43"], ["todo.tarefas", "Lista de tarefas", "#a78bfa"]].map(([id, name, color]) => ({ id, name, color, owner: "", hidden: false, due: true }));
  const items = new Map([
    ["todo.casa", [item("Pagar conta de luz", -2), item("Trocar filtro do ar-condicionado", 0), item("Tirar o lixo", 0), item("Levar o carro na revisão", 3), item("Comprar lâmpadas da varanda", null), item("Trocar o filtro de água", 5), item("Pintar o portão", 40)]],
    ["todo.compras", [item("Leite", null), item("Café", null), item("Detergente", null), item("Sabão em pó", null)]],
    ["todo.tarefas", [item("Renovar o seguro", 12), item("Marcar o oculista", null), item("Separar roupas para doar", null)]],
  ]);
  const rep = pendingIssues({ lists, items, now: now, extra: () => ({ repeat: "", points: 0, rooms: [], roomIds: [], equips: [], equipIds: [], external: null, photos: 0 }) });
  rep.tend = hist;
  return { hist, html: resolviaHtml(rep, { tema: "escuro", cor: "#F2C14E", parte: true, itens: false }) };
}

function memoria() {
  const block = (id, name, color, category, owner = "") => ({ id, name, color, category, owner, order: Number(id.slice(1)), created: now - 200 * DAY, slots: [], times: [] });
  const sheet = (id, block, k, text) => ({ id, block, text, created: now - (k + 3) * DAY, updated: now - k * DAY, times: [] });
  const data = {
    app: {}, periods: { manha: "05:00", tarde: "12:00", noite: "18:00" },
    categories: [{ id: "c1", name: "Trabalho", color: "azul", order: 1 }, { id: "c2", name: "Pessoal", color: "lilas", order: 2 }],
    blocks: [block("b1", "Trabalho", "azul", "c1"), block("b2", "Diário", "lilas", "c2", "Ana"), block("b3", "Ideias", "ouro", "")],
    pages: [
      sheet("p1", "b1", 1, "Reunião das 10h\n- [x] Levar o orçamento\n- [ ] Confirmar o horário com o Beto"), sheet("p2", "b1", 2, "Semana\n- [ ] Revisar o contrato\n- [x] Enviar a proposta"),
      sheet("p3", "b2", 0, "Hoje\nCaminhada de 40 minutos no parque."), sheet("p4", "b2", 9, "Domingo\nAlmoço com a família."),
      sheet("p5", "b3", 3, "Bolo de cenoura\n3 cenouras, 4 ovos, 1 xícara de óleo."), sheet("p6", "b3", 24, "Ideias para a casa\n- [ ] Prateleira na lavanderia\n- [ ] Luz na varanda"),
    ],
  };
  return { html: memoriaHtml(annotations(data, { now: now }), { tema: "escuro", cor: "#F2C14E", parte: true }) };
}

process.stdout.write(JSON.stringify({ cronologia: cronologia(), resolvia: resolvia(), memoria: memoria() }));
