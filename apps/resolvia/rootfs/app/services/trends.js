// Os gráficos de tendência, do histórico (data/history.js) e das idades (data/ages.js), os mesmos nos Gráficos (resolvia/historico/get), no
// Relatório (a página e o PDF) e na ferramenta indicadores do CorrerIA. Só conta: nada aqui lê arquivo nem relógio (o agora vem de fora).
import { DAY } from "../data/history.js";
import { STALE_DAYS } from "./per-task.js";
import { PEOPLE_COLORS, colorOfPerson } from "../shared/people-colors.js";
import { toIsoDay } from "../shared/dates.js";

/** O dia de "2026-12-13" ao meio-dia (sem pular nem repetir dia no horário de verão). */
const noon = (day) => {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y, m - 1, d, 12).getTime();
};
const sumDays = (day, n) => toIsoDay(noon(day) + n * DAY);
const mapData = (x) => (x && typeof x === "object" && !Array.isArray(x) ? x : null);
const between = (a, b) => Math.round((noon(b) - noon(a)) / DAY);
/** "13/12". */
export const short = (day) => `${Number(day.slice(8, 10))}/${Number(day.slice(5, 7))}`;
const oneTwo = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** Os dias de pelo menos 7 dias de histórico para a linha, e 14 para as semanas. */
export const MIN_ROW = 7;
export const MIN_WEEKS = 14;
export const WEEKS = 8;
export const PEOPLE_DAYS = 28;
export const DONE_DAYS = 30; // O feitas_30_dias de cada pessoa (a Carga por pessoa do CorrerIA)
export const REPEATED_DAYS = 90;
/** As faixas de Há quanto tempo estão na lista: a última é a das paradas (stale: o Parada depois de da casa). */
export function ranges(stale = STALE_DAYS) {
  const first = stale > 7 ? 7 : Math.floor(stale / 2);
  return [
    { key: "novas", nome: `Até ${oneTwo(first, "dia", "dias")}`, ate: first },
    { key: "meio", nome: first + 1 < stale ? `De ${first + 1} a ${stale} dias` : `${stale} dias`, ate: stale },
    { key: "late", nome: `Mais de ${stale} dias`, ate: Infinity },
  ];
}

/**
 * A cor de cada nome de Concluídas por pessoa, a da família no CronologIA (ofHome: [{nome, cor}]). Quem não tem uma fica com a primeira livre da
 * paleta, pela ordem dos nomes (passar na frente no gráfico não troca a cor de ninguém). Map nome → id da paleta.
 */
export function nameColors(names, ofHome = []) {
  const colors = new Map(names.map((n) => [n, colorOfPerson(ofHome, n)]));
  const used = new Set([...ofHome.map((p) => p.cor), ...colors.values()]);
  let k = 0;
  for (const n of [...names].sort((a, b) => a.localeCompare(b, "pt-BR"))) {
    if (colors.get(n)) continue;
    const color = PEOPLE_COLORS.find((c) => !used.has(c)) || PEOPLE_COLORS[k++ % PEOPLE_COLORS.length];
    used.add(color);
    colors.set(n, color);
  }
  return colors;
}

/** As listas de ids num dia: {p, a, h, c, f, retrato (alguma tem o retrato)}. */
function ofDay(d, ids) {
  const out = { p: 0, a: 0, h: 0, c: 0, f: 0, retrato: false };
  if (!d) return out;
  for (const id of ids) {
    const v = d.l[id];
    if (!v) continue;
    if (Number.isFinite(v.p)) {
      out.retrato = true;
      out.p += v.p;
      out.a += v.a || 0;
      out.h += v.h || 0;
    }
    out.c += v.c || 0;
    out.f += v.f || 0;
  }
  return out;
}

/**
 * Tudo o que os gráficos de tendência mostram, das listas ids: hist {inicio, dias, feitas}; idades {todo.x: {uid: ms}}
 * e idadesInicio (ms: desde quando o app anota as idades); repete: a repetição ligada; pessoas: as da casa, com a cor
 * [{nome, cor}]. Devolve {hoje, inicio, historico (os dias de histórico), atrasadas, semanas, idades, pessoas, repetidas, listas, feitas7, criadas7}.
 */
export function trends({ hist, idades: ages = {}, idadesInicio: startAges = 0, ids = [], now = Date.now(), repete: repeats = true, pessoas: ofHome = [], parada: stale = STALE_DAYS }) {
  const today = toIsoDay(now);
  const days = (hist && hist.dias) || {};
  const start = (hist && hist.inicio) || today;
  const historyLog = Math.max(1, between(start, today) + 1);
  const so = new Set(ids);

  // as atrasadas de cada dia com o retrato, dos últimos 60
  const series = [];
  for (let k = 59; k >= 0; k--) {
    const day = sumDays(today, -k);
    const x = ofDay(days[day], ids);
    if (x.retrato) series.push({ dia: day, n: x.a });
  }
  const nowA = series.length ? series[series.length - 1].n : 0;
  const ha7 = sumDays(today, -7);
  const beforePt = [...series].reverse().find((p) => p.dia <= ha7);
  const before = beforePt ? beforePt.n : null;
  const signalA = before === null ? "neutro" : nowA > before ? "ruim" : nowA < before || !nowA ? "bom" : "neutro";
  // a frase do alto do gráfico (a mesma na tela, no relatório e no PDF)
  const sentenceA =
    before === null
      ? `${oneTwo(nowA, "atrasado", "atrasados")} hoje`
      : nowA > before
        ? `Crescendo: ${nowA} hoje, ${before} há 7 dias`
        : nowA < before
          ? `Diminuindo: ${nowA} hoje, ${before} há 7 dias`
          : nowA
            ? `Iguais: ${nowA} hoje e há 7 dias`
            : "Nada atrasado";
  const late = { serie: series, agora: nowA, antes: before, sinal: signalA, frase: sentenceA, pronto: series.length >= MIN_ROW, falta: MIN_ROW };

  // criadas × concluídas, de 7 em 7 dias até hoje
  const without = [];
  for (let k = WEEKS - 1; k >= 0; k--) {
    const until = sumDays(today, -7 * k);
    const src = sumDays(until, -6);
    if (until < start) continue;
    let c = 0;
    let f = 0;
    for (let j = 0; j < 7; j++) {
      const x = ofDay(days[sumDays(src, j)], ids);
      c += x.c;
      f += x.f;
    }
    without.push({ de: src, ate: until, criadas: c, feitas: f });
  }
  const latest = without.slice(-4);
  const balance = latest.reduce((n, s) => n + s.feitas - s.criadas, 0);
  const at = latest.length === 1 ? "na semana" : `em ${latest.length} semanas`;
  const sentenceS = balance > 0 ? `A fila diminuiu: ${balance} a menos ${at}` : balance < 0 ? `A fila cresceu: ${-balance} a mais ${at}` : `A fila ficou igual ${at}`;
  const weekList = { serie: without, saldo: balance, sinal: balance > 0 ? "bom" : balance < 0 ? "ruim" : "neutro", frase: sentenceS, pronto: historyLog >= MIN_WEEKS, falta: MIN_WEEKS };

  // a idade de cada pendente; as que já estavam quando o app começou a anotar contam desde então
  const limits = ranges(stale);
  const bands = limits.map((f) => ({ key: f.key, nome: f.nome, n: 0 }));
  let since = 0;
  for (const id of ids) {
    for (const seen of Object.values(ages[id] || {})) {
      if (!Number.isFinite(seen)) continue;
      const d = Math.max(0, Math.floor((now - seen) / DAY));
      bands[limits.findIndex((f) => d <= f.ate)].n++;
      if (startAges && seen - startAges < 3600000) since++;
    }
  }
  const staleItems = bands[2].n;
  // Nada parado, mas alguns já estavam lá quando a contagem começou: ainda não dá para saber
  const dontKnow = !staleItems && since > 0;
  const agesOut = {
    faixas: bands,
    total: bands.reduce((n, f) => n + f.n, 0),
    paradas: staleItems,
    parada_dias: stale,
    desde: since && startAges ? { dia: toIsoDay(startAges), n: since } : null,
    sinal: staleItems ? "ruim" : dontKnow || !(bands[0].n + bands[1].n) ? "neutro" : "bom",
    frase: staleItems ? `${oneTwo(staleItems, "parado", "parados")} há mais de ${stale} dias` : dontKnow ? "" : `Nada parado há mais de ${stale} dias`,
  };

  // quem concluiu (4 semanas) e as repetidas (90 dias), das conclusões das listas
  const doneList = ((hist && hist.feitas) || []).filter((e) => so.has(e.l));
  const p28 = now - PEOPLE_DAYS * DAY;
  const p30 = now - DONE_DAYS * DAY;
  const p7 = toIsoDay(now - 6 * DAY);
  const who = new Map();
  const done30 = {};
  let noWho = 0;
  for (const e of doneList) {
    if (e.q && e.em >= p30) done30[e.q] = (done30[e.q] || 0) + 1;
    if (e.em < p28) continue;
    if (!e.q) {
      noWho++;
      continue;
    }
    const p = who.get(e.q) || { nome: e.q, n: 0, semana: 0 };
    p.n++;
    if (toIsoDay(e.em) >= p7) p.semana++;
    who.set(e.q, p);
  }
  const colors = nameColors([...who.keys()], ofHome);
  const peopleList = {
    linhas: [...who.values()].map((p) => ({ ...p, cor: colors.get(p.nome) })).sort((a, b) => b.n - a.n || a.nome.localeCompare(b.nome, "pt-BR")),
    sem: noWho,
    dias: PEOPLE_DAYS,
    feitas30: done30,
  };

  let repeated = null;
  if (repeats) {
    const r90 = now - REPEATED_DAYS * DAY;
    const by = new Map();
    for (const e of doneList) {
      if (!e.r || e.em < r90) continue;
      const r = by.get(e.r) || { id: e.r, nome: e.n || "Tarefa", ok: 0, late: 0, sem: 0 };
      r.nome = e.n || r.nome;
      if (e.ok === true) r.ok++;
      else if (e.ok === false) r.late++;
      else r.sem++;
      by.set(e.r, r);
    }
    const rows = [...by.values()].sort((a, b) => b.late - a.late || b.ok + b.late + b.sem - (a.ok + a.late + a.sem) || a.nome.localeCompare(b.nome, "pt-BR"));
    const late = rows.reduce((n, r) => n + r.late, 0);
    const ok = rows.reduce((n, r) => n + r.ok, 0);
    const sentence = late ? `${oneTwo(late, "atrasado", "atrasados")} e ${ok} em dia` : ok ? `Todos em dia: ${ok}` : "Sem prazo para comparar";
    repeated = { linhas: rows, ok, late, dias: REPEATED_DAYS, sinal: late ? "ruim" : ok ? "bom" : "neutro", frase: sentence };
  }

  // cada lista: quanto as pendentes mudaram em 7 dias (com o retrato de lá)
  const allLists = {};
  const todayD = days[today];
  const beforeD = days[ha7];
  for (const id of ids) {
    const a = todayD && todayD.l[id];
    const b = beforeD && beforeD.l[id];
    if (a && b && Number.isFinite(a.p) && Number.isFinite(b.p)) allLists[id] = { d7: a.p - b.p };
  }
  // Cada cômodo (rc) e cada equipamento ou bem (ec): quanto as pendentes mudaram em 7 dias, das listas com o retrato dos lugares nos dois dias
  // ; sem ele, null (Por cômodo e Por bens ficam sem a tendência)
  const place = (k) => {
    let out = null;
    for (const id of ids) {
      const a = todayD && todayD.l[id] && mapData(todayD.l[id][k]);
      const b = beforeD && beforeD.l[id] && mapData(beforeD.l[id][k]);
      if (!a || !b) continue;
      out = out || {};
      for (const [x, n] of Object.entries(a)) out[x] = (out[x] || 0) + (Number(n) || 0);
      for (const [x, n] of Object.entries(b)) out[x] = (out[x] || 0) - (Number(n) || 0);
    }
    return out;
  };
  const places = { comodos: place("rc"), equipamentos: place("ec") };

  // as concluídas e as criadas dos últimos 7 dias (hoje incluído) e dos 7 de antes
  const account = (src, n) => {
    const out = { c: 0, f: 0 };
    for (let j = 0; j < n; j++) {
      const x = ofDay(days[sumDays(src, j)], ids);
      out.c += x.c;
      out.f += x.f;
    }
    return out;
  };
  const s7 = account(p7, 7);
  const s14 = account(sumDays(p7, -7), 7);
  const hj = ofDay(todayD, ids);
  return {
    hoje: today,
    inicio: start,
    historico: historyLog,
    atrasadas: late,
    semanas: weekList,
    idades: agesOut,
    pessoas: peopleList,
    repetidas: repeated,
    listas: allLists,
    lugares: places,
    feitas7: s7.f,
    criadas7: s7.c,
    feitasAntes: s14.f,
    criadasAntes: s14.c,
    hojeTem: hj.retrato ? { p: hj.p, a: hj.a, h: hj.h } : null,
  };
}

/** Os meses do histórico (até 12): o último retrato de cada um e as criadas e concluídas por semana (a média do mês). */
export function monthly(hist, ids, now = Date.now()) {
  const days = (hist && hist.dias) || {};
  const months = new Map();
  for (const day of Object.keys(days).sort()) {
    const x = ofDay(days[day], ids);
    const month = day.slice(0, 7);
    const m = months.get(month) || { mes: month, dias: 0, c: 0, f: 0, ret: null };
    m.dias++;
    m.c += x.c;
    m.f += x.f;
    if (x.retrato) m.ret = x;
    months.set(month, m);
  }
  const today = toIsoDay(now).slice(0, 7);
  const by = (n, d) => Math.round(((n * 7) / d) * 10) / 10;
  return [...months.values()]
    .filter((m) => m.mes <= today)
    .slice(-12)
    .map((m) => ({ mes: m.mes, ...(m.ret ? { atrasados: m.ret.a, pendentes: m.ret.p } : {}), criadas_semana: by(m.c, m.dias), concluidas_semana: by(m.f, m.dias) }));
}

/**
 * Os nomes das paradas há mais de parada dias (das listas ids), da mais velha para a mais nova: idades {todo.x: {uid: ms}} e nomes {todo.x: {uid: o nome
 * da tarefa pendente}}; sem o nome (a tarefa saiu ou foi concluída), fica de fora.
 */
export function stopsOf({ idades: ages = {}, ids = [], nomes: names = {}, now = Date.now(), parada: stale = STALE_DAYS }) {
  const out = [];
  for (const id of ids) {
    for (const [uid, seen] of Object.entries(ages[id] || {})) {
      const name = String(((names[id] || {})[uid]) || "").trim();
      if (name && Number.isFinite(seen) && Math.floor((now - seen) / DAY) > stale) out.push([seen, name]);
    }
  }
  return out.sort((a, b) => a[0] - b[0] || a[1].localeCompare(b[1], "pt-BR")).map(([, name]) => name);
}

/**
 * Os sinais ruins de agora, para o Agora do CorrerIA e as rondas: [{id, texto, detalhe}]. paradas: os nomes delas (o stopsOf): o detalhe diz até
 * 3, a mais velha primeiro, inteiras, e «e mais N», como o InventarIA e a CronologIA; sem os nomes, «N tarefas».
 */
export function signals(t, { due = true, paradas: stops = [] } = {}) {
  const out = [];
  // Sem o Controlar prazos, nada de atrasadas
  if (due && t.atrasadas.antes !== null && t.atrasadas.agora > t.atrasadas.antes)
    out.push({ id: "atrasadas_crescendo", texto: "Atrasadas crescendo", detalhe: `${t.atrasadas.agora} agora, ${t.atrasadas.antes} há 7 dias` });
  const n = t.idades.paradas;
  if (n) {
    const view = stops.slice(0, 3);
    const detail = view.length ? `${view.join(", ")}${n > view.length ? ` e mais ${n - view.length}` : ""}` : oneTwo(n, "tarefa", "tarefas");
    out.push({ id: "paradas_30d", texto: `Paradas há mais de ${t.idades.parada_dias} dias`, detalhe: detail }); // o id é o combinado com o CorrerIA, com qualquer número de dias
  }
  return out;
}

const max24 = (xs) => xs.slice(-24);
const nm = (s) => String(s || "").slice(0, 40);

/**
 * A ferramenta indicadores do CorrerIA: {app, em, itens, mensal, pessoas?, graficos?}. t: trends(); agora: {p, a, h}
 * (as de agora, das listas que aparecem); due: Controlar prazos; mensal: mensal(); retratoPessoas: {Ana: {p, a}} (pelo De
 * quem é); fotos: os gráficos de agora do relatório (graficos() do report.js) ou null; comGraficos: graficos: true.
 */
export function indicators({ t, agora: now, due = true, meses: months = [], retratoPessoas: peopleSnapshot = {}, fotos: photos = null, comGraficos: withCharts = false }) {
  const items = [];
  items.push({ id: "pendentes", titulo: "Pendentes", valor: now.p, unidade: "itens", sinal: "neutro" });
  if (due) {
    const a = t.atrasadas;
    // nenhuma, ou menos que há 7 dias: bom; as outras, ruim
    const less = a.antes !== null && now.a < a.antes;
    items.push({ id: "atrasados", titulo: "Atrasadas", valor: now.a, unidade: "itens", sinal: !now.a || less ? "bom" : "ruim", detalhe: a.antes !== null ? `${a.antes} há 7 dias` : "" });
    items.push({ id: "vencem_hoje", titulo: "Vencem hoje", valor: now.h, unidade: "itens", sinal: "neutro", detalhe: "" });
  }
  items.push({ id: "paradas_30d", titulo: `Paradas há mais de ${t.idades.parada_dias} dias`, valor: t.idades.paradas, unidade: "itens", sinal: t.idades.paradas ? "ruim" : t.idades.desde ? "neutro" : "bom", detalhe: t.idades.desde ? `${t.idades.desde.n} contadas desde ${short(t.idades.desde.dia)}` : "" });
  items.push({ id: "criadas_semana", titulo: "Criadas na semana", valor: t.criadas7, unidade: "itens", sinal: "neutro", detalhe: `${t.criadasAntes} na semana anterior` });
  items.push({ id: "concluidas_semana", titulo: "Concluídas na semana", valor: t.feitas7, unidade: "itens", sinal: t.feitas7 > t.criadas7 ? "bom" : t.feitas7 < t.criadas7 ? "ruim" : "neutro", detalhe: `${t.feitasAntes} na semana anterior` });
  for (const i of items) if (!i.detalhe) delete i.detalhe;
  const out = { app: "resolvia", em: t.hoje, itens: items, mensal: months };
  // As chaves da Carga por pessoa do CorrerIA: feitas_30_dias (quem concluiu), abertas e atrasadas (o De quem é)
  const peopleList = {};
  for (const [name, n] of Object.entries(t.pessoas.feitas30 || {})) peopleList[name] = { feitas_30_dias: n, concluidas_semana: 0 };
  for (const p of t.pessoas.linhas) peopleList[p.nome] = { feitas_30_dias: 0, ...(peopleList[p.nome] || {}), concluidas_semana: p.semana };
  for (const [name, r] of Object.entries(peopleSnapshot)) {
    peopleList[name] = { feitas_30_dias: 0, concluidas_semana: 0, ...(peopleList[name] || {}), abertas: r.p, ...(due ? { atrasadas: r.a } : {}) };
  }
  if (Object.keys(peopleList).length) out.pessoas = peopleList;
  if (withCharts) out.graficos = compactCharts(t, photos, due);
  return out;
}

/** As séries de cada gráfico, curtas (até 24 pontos), sem o texto das tarefas: só números, os nomes das pessoas, das listas e dos lugares. */
export function compactCharts(t, photos, due = true) {
  const g = [];
  const isReady = (x, missing) => (x ? {} : { ainda: `juntando dados: aparece com ${missing} dias de histórico` });
  if (due) {
    g.push({ id: "atrasadas_tempo", titulo: "Atrasados ao longo do tempo", pergunta: "As atrasadas estão crescendo?", sinal: t.atrasadas.sinal, serie: max24(t.atrasadas.serie), ...isReady(t.atrasadas.pronto, MIN_ROW) });
  }
  g.push({ id: "criadas_concluidas", titulo: "Criados × concluídos por semana", pergunta: "A fila está diminuindo?", sinal: t.semanas.sinal, serie: t.semanas.serie.map((s) => ({ ate: s.ate, criadas: s.criadas, concluidas: s.feitas })), ...isReady(t.semanas.pronto, MIN_WEEKS) });
  g.push({ id: "idade_pendencias", titulo: "Há quanto tempo estão pendentes", pergunta: "Tem coisa parada há muito tempo?", sinal: t.idades.sinal, serie: t.idades.faixas.map((f) => ({ faixa: f.nome, n: f.n })), ...(t.idades.desde ? { desde: t.idades.desde } : {}) });
  g.push({ id: "concluidas_pessoa", titulo: "Concluídos por pessoa", pergunta: "Quem mais concluiu nas últimas 4 semanas?", sinal: "neutro", serie: max24(t.pessoas.linhas.map((p) => ({ nome: nm(p.nome), n: p.n }))), sem_quem: t.pessoas.sem });
  if (t.repetidas) {
    g.push({ id: "repetidas", titulo: "Repetidos: em dia × atrasados", pergunta: "As tarefas que se repetem são feitas no prazo?", sinal: t.repetidas.sinal, serie: t.repetidas.linhas.slice(0, 24).map((r) => ({ em_dia: r.ok, atrasadas: r.late })), em_dia: t.repetidas.ok, atrasadas: t.repetidas.late });
  }
  // O sinal e a frase de cada um (services/chart-signal.js) e, nos lugares, as atrasadas e a mudança em 7 dias
  const each = (id, title, question, c, fn) =>
    c && g.push({ id, titulo: title, pergunta: question, sinal: c.sinal || "neutro", ...(c.frase ? { nota: c.frase } : {}), serie: c.rows.slice(0, 24).map(fn), ...(c.none ? { sem: c.none } : {}) });
  const place = (r) => ({ nome: nm(r.name), n: r.n, ...(r.late ? { atrasadas: r.late } : {}), ...(r.d7 ? { d7: r.d7 } : {}) });
  if (photos) {
    each("por_lista", "Por lista", "Onde estão as pendências e as atrasadas?", photos.lists, place);
    each("por_prazo", "Por prazo", "Quanto já passou do prazo?", photos.due, (r) => ({ nome: r.name, n: r.n }));
    each("por_comodo", "Por cômodo", "Qual cômodo tem mais coisa para fazer?", photos.rooms, place);
    each("por_equipamento", photos.equips ? photos.equips.title : "Por equipamento", "Qual equipamento tem mais coisa para fazer?", photos.equips, place);
    each("quem_faz", "Quem faz", "Quanto é serviço externo?", photos.who, (r) => ({ nome: nm(r.name), n: r.n }));
  }
  return g;
}

