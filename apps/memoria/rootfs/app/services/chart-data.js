// Estatísticas puras para a aba Gráficos do MemorIA (reaproveitadas pela tela e pelos testes). Cada gráfico mostra um sinal bom ou ruim que leva a
// uma ação; contagens paradas (os maiores blocos, as palavras) saíram. Os mesmos números na tela (frontend/src/screens/charts.js), no Relatório
// (reports/report.js: a página e o PDF) e na ferramenta indicadores do CorrerIA (ai/tools.js): memoriaChartStats faz as contas e
// memoryCards, o que cada gráfico diz. O histórico (data/history.js) entra como `hist`: {desde, edicoes: [[dia, bloco, pessoa, n]], marcas:
// [[dia, bloco]], checks: {chave: [aberto_desde, feito_em?]}}; sem ele, as contas usam só as datas das folhas. O Quem escreve diz bom ou ruim
// (whoSignal: a escrita caiu, ou uma pessoa só escreveu) e os indicadores levam o lembretes_7_dias (reminders7Days: o que abre sozinho no resto de
// hoje e nos 6 dias seguintes).
import { buildSchedule, dayReminders, fmtMin, minutesOf } from "./schedule.js";
import { checkOf } from "../helpers/writing.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { IDLE_DAYS, idleOf } from "./block-days.js";

export const MS_PER_DAY = 86400000;
/** As palavras do prazo dos parados: os dias, quando todos os blocos têm o mesmo; senão, o prazo de cada um. */
function idleWords(blocks) {
  const [days, ...others] = [...new Set(blocks.map(idleOf))];
  return others.length ? { paradosDesde: "há mais tempo que o prazo de cada um", paradosMais: "há mais do dobro do prazo" } : { paradosDesde: `há ${days || IDLE_DAYS} dias ou mais`, paradosMais: `há mais de ${(days || IDLE_DAYS) * 2} dias` };
}
/** Entra no ranking dos parados com o prazo do bloco (Ajustes do bloco › Parado depois de, 30 dias de início); 🔴 com mais do dobro dele. */
export const NO_BAD_WRITING = 14; // 🔴 o diário sem nada escrito há 14 dias
export const TIMES = 7; // abre sozinho: as últimas 7 vezes sem nada escrito
export const LIST_ITEM = 7; // um item aberto entra na lista com uma semana
export const STALE_ITEM = 30; // 🔴 aberto há 30 dias ou mais
export const WEEKS = 16; // o calendário do Hábito de escrita
export const MERGING = 14; // dias de histórico para o Quem escreve
export const MIN_DROP = 4; // o Quem escreve só fala em queda com 4 folhas ou mais nas 4 semanas de antes (uma por semana)
export const REMINDER_DAYS = 7; // os lembretes_7_dias: hoje e os 6 dias seguintes
const NEXT_ONES = 3; // os próximos blocos no detalhe do lembretes_7_dias
const MAX_LINES = 8;
const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const pad = (n) => String(n).padStart(2, "0");

const midnight = (day) => {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y, m - 1, d);
};
/** Quantos dias de um dia a outro (AAAA-MM-DD), contando pelo calendário (a hora de verão não muda a conta). */
export const daysBetween = (a, b) => Math.round((midnight(b) - midnight(a)) / MS_PER_DAY);
const sumDays = (day, n) => {
  const d = midnight(day);
  d.setDate(d.getDate() + n);
  return toIsoDay(d.getTime());
};
const ymOf = (ms) => toIsoDay(ms).slice(0, 7);
const byName = (a, b) => String(a.nome).localeCompare(String(b.nome), "pt-BR");

/** Os itens das caixas de marcar de um texto: [{texto, feito}] (o texto sem a caixa, os espaços juntos). */
export function itemsOf(text) {
  const out = [];
  for (const line of String(text || "").split("\n")) {
    const c = checkOf(line);
    if (!c) continue;
    const text = line.slice(c.len).replace(/\s+/g, " ").trim().slice(0, 200);
    if (text) out.push({ texto: text, feito: c.done });
  }
  return out;
}

/** A chave de um item no registro das caixas: o id da folha e um resumo do texto (FNV-1a, 32 bits): o texto não vai. */
export function itemKey(pageId, text) {
  let h = 0x811c9dc5;
  const s = String(text || "");
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return `${pageId}:${h.toString(36)}`;
}

/** O histórico como as contas usam (de um arquivo velho ou de nada, vazio). */
export function histOk(hist) {
  const h = hist && typeof hist === "object" ? hist : {};
  return {
    desde: typeof h.desde === "string" ? h.desde : "",
    edicoes: Array.isArray(h.edicoes) ? h.edicoes.filter((e) => Array.isArray(e) && typeof e[0] === "string") : [],
    marcas: Array.isArray(h.marcas) ? h.marcas.filter((e) => Array.isArray(e) && typeof e[0] === "string") : [],
    checks: h.checks && typeof h.checks === "object" ? h.checks : {},
  };
}

/** A última escrita de um bloco: a folha mudada por último; sem folhas, quando o bloco foi criado ou mudado. */
export const lastWrite = (b, pgs) => Math.max(0, ...pgs.map((p) => Number(p.updated) || Number(p.created) || 0)) || Number(b.updated) || Number(b.created) || 0;

/**
 * As contas dos Gráficos (e do Relatório e dos indicadores).
 * @param {object} data { blocks, pages, periods, marks, app }
 * @param {object} [opts] now; ownersOn (Controle por pessoa); who ("*", "__casa__" ou o nome: de quem é o bloco);
 *   includeArchived; hist (o histórico); blocos (um Set de ids: só esses, a escolha do Relatório)
 */
export function memoriaChartStats(data, { now = Date.now(), ownersOn = true, who = "*", includeArchived = false, hist = null, blocos: blockList = null } = {}) {
  const allBlocks = Array.isArray(data && data.blocks) ? data.blocks : [];
  const allPages = Array.isArray(data && data.pages) ? data.pages : [];
  const H = histOk(hist);
  const today = toIsoDay(now);

  const ofWho = (b) => {
    if (!ownersOn || !who || who === "*") return true;
    if (who === "__casa__") return !b.owner;
    return (b.owner || "") === who;
  };
  const scopedAll = allBlocks.filter((b) => ofWho(b) && (!blockList || blockList.has(b.id)));
  const blocks = scopedAll.filter((b) => includeArchived || !b.archived);
  const actives = scopedAll.filter((b) => !b.archived);
  const pagesByBlock = new Map(scopedAll.map((b) => [b.id, []]));
  for (const p of allPages) if (pagesByBlock.has(p.block)) pagesByBlock.get(p.block).push(p);
  const pgsOf = (b) => pagesByBlock.get(b.id) || [];
  const inScope = new Set(blocks.map((b) => b.id));
  // sem filtro nenhum, o histórico dos blocos que já saíram também conta (a escrita aconteceu)
  const noFilter = !blockList && (!ownersOn || !who || who === "*");
  const knownItems = new Set(allBlocks.map((b) => b.id));
  const histIn = (id) => inScope.has(id) || (noFilter && !knownItems.has(id));

  // 1. Blocos parados: os dias sem escrever em cada bloco ativo
  const idle = actives
    .map((b) => {
      const last = lastWrite(b, pgsOf(b));
      return { id: b.id, nome: b.name, cor: b.color || "lilas", dias: last ? Math.max(0, Math.floor((now - last) / MS_PER_DAY)) : 0, ruim: false, prazo: idleOf(b) };
    })
    .filter((p) => p.dias >= p.prazo)
    .map(({ prazo: limit, ...p }) => ({ ...p, ruim: p.dias > limit * 2 }))
    .sort((a, b) => b.dias - a.dias || byName(a, b));

  // 2. Hábito de escrita: os dias com alguma folha nova ou mudada (as datas das folhas e o registro de cada dia)
  const ofSheets = new Map();
  const ofLog = new Map();
  for (const b of blocks) {
    for (const p of pgsOf(b)) {
      const done = new Set([p.created, p.updated].filter((t) => Number(t) > 0).map((t) => toIsoDay(Number(t))));
      for (const d of done) ofSheets.set(d, (ofSheets.get(d) || 0) + 1);
    }
  }
  for (const [d, b, , n] of H.edicoes) if (histIn(b)) ofLog.set(d, (ofLog.get(d) || 0) + (Number(n) || 1));
  const byDay = new Map(ofSheets);
  for (const [d, n] of ofLog) byDay.set(d, Math.max(n, byDay.get(d) || 0));
  const withWriting = [...byDay.keys()].filter((d) => d <= today && byDay.get(d) > 0).sort();
  const lastDay = withWriting.length ? withWriting[withWriting.length - 1] : "";
  const daysWithoutWriting = lastDay ? daysBetween(lastDay, today) : null;
  const byMonth = {};
  let week = 0;
  let weekBefore = 0;
  for (const [d, n] of byDay) {
    if (d > today) continue;
    byMonth[d.slice(0, 7)] = (byMonth[d.slice(0, 7)] || 0) + n;
    const ha = daysBetween(d, today);
    if (ha < 7) week += n;
    else if (ha < 14) weekBefore += n;
  }
  const start = sumDays(today, -(WEEKS - 1) * 7 - midnight(today).getDay()); // o domingo de 15 semanas atrás
  const weekList = [];
  let daysInCalendar = 0;
  let writtenDays = 0;
  for (let w = 0; w < WEEKS; w++) {
    const col = [];
    for (let k = 0; k < 7; k++) {
      const day = sumDays(start, w * 7 + k);
      if (day > today) {
        col.push(null);
        continue;
      }
      const n = byDay.get(day) || 0;
      daysInCalendar += 1;
      if (n) writtenDays += 1;
      col.push({ dia: day, n });
    }
    weekList.push(col);
  }

  // 3. Abrem sozinhos, mas ninguém escreve: os blocos com horário sem nada escrito (nem marcado no Agora) nas últimas vezes. Fora dos Gráficos e do
  // Relatório; fica só o indicador abrem_sem_escrita da ferramenta indicadores, que o quadro e a ronda do CorrerIA usam
  const logUsage = new Map();
  const didUse = (b, t) => logUsage.set(b, Math.max(logUsage.get(b) || 0, t));
  for (const [d, b] of [...H.edicoes, ...H.marcas]) didUse(b, midnight(d).getTime() + MS_PER_DAY - 1);
  const pageBlock = new Map(allPages.map((p) => [p.id, p.block]));
  for (const [pid, m] of Object.entries((data && data.marks) || {})) {
    const at = m && typeof m.at === "string" ? new Date(`${m.at}:00`).getTime() : NaN;
    if (pageBlock.has(pid) && Number.isFinite(at)) didUse(pageBlock.get(pid), at);
  }
  const minutesCount = new Map();
  for (const e of buildSchedule(data || {}, { person: "" })) {
    if (!minutesCount.has(e.block)) minutesCount.set(e.block, new Set());
    minutesCount.get(e.block).add(e.min);
  }
  const noWriting = [];
  for (const b of actives) {
    const mins = minutesCount.get(b.id);
    if (!mins || !mins.size) continue;
    const since = Math.max(lastWrite(b, pgsOf(b)), Number(b.created) || 0, logUsage.get(b.id) || 0);
    let times = 0;
    let day = toIsoDay(since || now);
    for (let k = 0; k <= 400 && day <= today; k++, day = sumDays(day, 1)) {
      const base = midnight(day);
      for (const m of mins) {
        const t = new Date(base.getFullYear(), base.getMonth(), base.getDate(), Math.floor(m / 60), m % 60).getTime();
        if (t > since && t <= now) times += 1;
      }
    }
    if (times >= TIMES) noWriting.push({ id: b.id, nome: b.name, cor: b.color || "lilas", vezes: times, dias: Math.max(0, Math.floor((now - since) / MS_PER_DAY)), porDia: mins.size });
  }
  noWriting.sort((a, b) => b.vezes - a.vezes || byName(a, b));

  // 4. Checklists abertos há muito tempo: desde quando cada item aberto está aberto (o registro; sem ele, a última vez que a
  // folha mudou, a primeira vez em que se vê o item)
  const openItems = [];
  for (const b of blocks) {
    for (const p of pgsOf(b)) {
      for (const it of itemsOf(p.text)) {
        if (it.feito) continue;
        const key = itemKey(p.id, it.texto);
        const reg = H.checks[key];
        const since = Array.isArray(reg) && typeof reg[0] === "string" ? reg[0] : toIsoDay(Number(p.updated) || Number(p.created) || now);
        openItems.push({ chave: key, bloco: b.id, nome: b.name, cor: b.color || "lilas", folha: p.id, texto: it.texto, desde: since, dias: Math.max(0, daysBetween(since, today)) });
      }
    }
  }
  openItems.sort((a, b) => b.dias - a.dias || byName(a, b));
  const staleItems = openItems.filter((x) => x.dias >= STALE_ITEM).length;

  // 5. Ritmo de escrita: as folhas novas de cada um dos últimos 6 meses
  const todayD = new Date(now);
  const pace = [];
  const monthMap = new Map();
  for (let i = 5; i >= 0; i--) {
    const d = new Date(todayD.getFullYear(), todayD.getMonth() - i, 1);
    const item = { ym: `${d.getFullYear()}-${pad(d.getMonth() + 1)}`, label: MONTHS[d.getMonth()], folhas: 0 };
    pace.push(item);
    monthMap.set(item.ym, item);
  }
  for (const b of blocks) for (const p of pgsOf(b)) {
    const m = monthMap.get(ymOf(Number(p.created) || Number(p.updated) || 0));
    if (m) m.folhas += 1;
  }

  // 6. Quem escreve: as folhas escritas por pessoa em cada uma das últimas 8 semanas (só pelo registro)
  const peopleList = new Map();
  for (const [d, b, who, n] of H.edicoes) {
    if (!who || !histIn(b) || d > today) continue;
    const w = 7 - Math.floor(daysBetween(d, today) / 7);
    if (w < 0 || w > 7) continue;
    if (!peopleList.has(who)) peopleList.set(who, { nome: who, semanas: [0, 0, 0, 0, 0, 0, 0, 0] });
    peopleList.get(who).semanas[w] += Number(n) || 1;
  }
  const whoWrites = [...peopleList.values()]
    .map((p) => ({ ...p, ultimas4: p.semanas.slice(4).reduce((a, n) => a + n, 0), antes4: p.semanas.slice(0, 4).reduce((a, n) => a + n, 0) }))
    .sort((a, b) => b.ultimas4 - a.ultimas4 || byName(a, b));
  const merging = !H.desde || daysBetween(H.desde, today) < MERGING;
  // Quantas pessoas o Quem escreve conhece: com uma só, «só ela escreveu» não diz nada
  const home = new Set([...whoWrites.map((p) => p.nome), ...actives.map((b) => b.owner).filter(Boolean)].map(fold));

  return {
    resumo: {
      blocos: blocks.length,
      arquivados: scopedAll.filter((b) => !!b.archived).length,
      folhas: blocks.reduce((n, b) => n + pgsOf(b).length, 0),
      parados: idle.filter((p) => p.ruim).length,
      ...idleWords(actives),
      semEscrever: daysWithoutWriting,
      itensVelhos: staleItems,
      abremSemEscrita: noWriting.length,
    },
    parados: idle,
    habito: { semanas: weekList, ultimoDia: lastDay, diasSemEscrever: daysWithoutWriting, diasEscritos: writtenDays, diasNoCalendario: daysInCalendar, porMes: byMonth, semana: week, semanaAntes: weekBefore },
    semEscrita: noWriting,
    abertos: openItems,
    ritmo: pace,
    pessoas: ownersOn ? whoWrites : [],
    pessoasCasa: ownersOn ? home.size : 0,
    juntando: merging,
  };
}

const plural = (n, one, several) => `${n} ${n === 1 ? one : several}`;
const shortDay = (day) => `${day.slice(8, 10)}/${day.slice(5, 7)}`;
/** O nível de cor de um dia do calendário: 0 (nada) a 4 (5 folhas ou mais). */
export const dayLevel = (n) => (n <= 0 ? 0 : n === 1 ? 1 : n === 2 ? 2 : n <= 4 ? 3 : 4);

/** Os números do alto dos Gráficos e do Relatório (o ruim em vermelho): [{id, titulo, ic, valor, nota, ruim}]. */
export function memoryNumbers(st) {
  const r = st.resumo;
  const without = r.semEscrever;
  return [
    { id: "parados", titulo: "Parados", ic: "archive", valor: String(r.parados), nota: r.paradosMais, ruim: r.parados > 0 },
    { id: "sem_escrever", titulo: "Sem escrever", ic: "pen-line", valor: without == null ? "—" : plural(without, "dia", "dias"), nota: without == null ? "nenhuma folha" : without >= NO_BAD_WRITING ? "diário parado" : "desde a última folha", ruim: without != null && without >= NO_BAD_WRITING },
    { id: "itens", titulo: "Itens abertos", ic: "list-checks", valor: String(r.itensVelhos), nota: `há ${STALE_ITEM} dias ou mais`, ruim: r.itensVelhos > 0 },
  ];
}

/** «1.234,5». O Node da imagem (Alpine) só tem o inglês, e o toLocaleString("pt-BR") dizia «3.8 por mês». */
const decimal = (n) => {
  const [integer, rest] = String(Math.round(n * 10) / 10).split(".");
  return `${integer.replace(/\B(?=(\d{3})+(?!\d))/g, ".")}${rest ? `,${rest}` : ""}`;
};

/** Como o Ritmo de escrita está: o mês passado com a média dos 4 de antes. */
function paceSignal(pace) {
  const before = pace.slice(0, 4).map((m) => m.folhas);
  const media = before.reduce((a, n) => a + n, 0) / before.length;
  const past = pace[4].folhas;
  // com menos de uma folha por mês, a média não diz nada
  if (media < 1) return { sinal: "neutro", sub: "Folhas novas por mês" };
  const m = `${decimal(media)} por mês`;
  if (past >= media) return { sinal: "bom", sub: `${pace[4].label}: na média ou acima (${m})` };
  if (past < media / 2) return { sinal: "ruim", sub: `${pace[4].label}: menos da metade da média (${m})` };
  return { sinal: "neutro", sub: `${pace[4].label}: abaixo da média (${m})` };
}

/** Uma pessoa que escreveu menos da metade das 4 semanas de antes (com uma folha por semana ou mais antes). */
const fell = (now, before) => before >= MIN_DROP && now < before / 2;

/**
 * 1.107.0 (o Quem escreve sempre neutro não dizia nada): as últimas 4 semanas da casa com as 4 de antes (menos da metade é
 * ruim; igual ou mais, bom) e uma pessoa só escrevendo quando a casa tem mais gente (ruim).
 */
function whoSignal(st) {
  if (st.juntando || !st.pessoas.length) return { sinal: "neutro", sub: "" };
  const now = st.pessoas.reduce((a, p) => a + p.ultimas4, 0);
  const before = st.pessoas.reduce((a, p) => a + p.antes4, 0);
  const account = `${plural(now, "folha", "folhas")} nas últimas 4 semanas (antes, ${before})`;
  if (fell(now, before)) return { sinal: "ruim", sub: `A escrita caiu: ${account}` };
  const wrote = st.pessoas.filter((p) => p.ultimas4 > 0);
  if (wrote.length === 1 && st.pessoasCasa > 1) return { sinal: "ruim", sub: `Só ${wrote[0].nome} escreveu nas últimas 4 semanas` };
  if (now >= before) return { sinal: "bom", sub: account };
  return { sinal: "neutro", sub: `Abaixo das 4 semanas de antes: ${account}` };
}

/**
 * O que cada gráfico diz (o título, o ícone, a pergunta, o sinal, a linha de baixo e as linhas), na ordem da tela: a tela,
 * o Relatório e os indicadores usam o mesmo. Cada linha: {id?, nome, detalhe?, cor?, valor, texto, ruim?}.
 */
export function memoryCards(st, { ownersOn = true } = {}) {
  const r = st.resumo;
  const h = st.habito;
  const itemList = (rows, f) => rows.slice(0, MAX_LINES).map(f);
  const out = [
    {
      id: "parados",
      titulo: "Blocos parados",
      ic: "archive",
      pergunta: "Que blocos estão sem ninguém escrever há mais tempo?",
      sinal: r.parados ? "ruim" : st.parados.length ? "neutro" : "bom",
      sub: r.parados ? `${plural(r.parados, "bloco parado", "blocos parados")} ${r.paradosMais}` : `Sem escrita ${r.paradosDesde}`,
      linhas: itemList(st.parados, (p) => ({ id: p.id, nome: p.nome, cor: p.cor, valor: p.dias, texto: `${p.dias} dias`, ruim: p.ruim })),
      mais: Math.max(0, st.parados.length - MAX_LINES),
      vazio: `Nenhum bloco sem escrita ${r.paradosDesde}.`,
    },
    {
      id: "habito",
      titulo: "Hábito de escrita",
      ic: "calendar-days",
      pergunta: "Em que dias alguém escreveu ou mudou uma folha?",
      tipo: "calendario",
      sinal: h.diasSemEscrever == null ? "neutro" : h.diasSemEscrever >= NO_BAD_WRITING ? "ruim" : "bom",
      sub:
        h.diasSemEscrever == null
          ? "Nenhuma folha escrita"
          : h.diasSemEscrever >= NO_BAD_WRITING
            ? `Diário parado: nada escrito há ${h.diasSemEscrever} dias (desde ${shortDay(h.ultimoDia)})`
            : `${h.diasSemEscrever === 0 ? "Escrito hoje" : `Última escrita há ${plural(h.diasSemEscrever, "dia", "dias")}`} · ${plural(h.diasEscritos, "dia", "dias")} com escrita em ${WEEKS} semanas`,
      semanas: h.semanas,
    },
    {
      id: "checklists",
      titulo: "Itens sem marcar há muito tempo",
      ic: "list-checks",
      pergunta: "Que itens estão sem marcar há mais tempo?",
      sinal: r.itensVelhos ? "ruim" : "bom",
      sub: r.itensVelhos ? `${plural(r.itensVelhos, "item aberto", "itens abertos")} há ${STALE_ITEM} dias ou mais` : st.abertos.length && st.abertos[0].dias >= LIST_ITEM ? `Há mais tempo: ${st.abertos[0].dias} dias` : `Nenhum item aberto há ${STALE_ITEM} dias`,
      linhas: itemList(
        st.abertos.filter((x) => x.dias >= LIST_ITEM),
        (x) => ({ id: x.bloco, folha: x.folha, nome: x.texto, detalhe: x.nome, cor: x.cor, valor: x.dias, texto: `${x.dias} dias`, ruim: x.dias >= STALE_ITEM }),
      ),
      mais: Math.max(0, st.abertos.filter((x) => x.dias >= LIST_ITEM).length - MAX_LINES),
      vazio: "Nenhum item aberto há uma semana ou mais.",
    },
    { id: "ritmo", titulo: "Ritmo de escrita", ic: "calendar-clock", pergunta: "Quantas folhas novas por mês nos últimos 6 meses?", tipo: "colunas", ...paceSignal(st.ritmo), colunas: st.ritmo.map((m) => ({ label: m.label, n: m.folhas })) },
  ];
  if (ownersOn)
    out.push({
      id: "pessoas",
      titulo: "Quem escreve",
      ic: "users",
      pergunta: "Quantas folhas cada pessoa escreveu nas últimas semanas?",
      ...whoSignal(st),
      juntando: st.juntando,
      linhas: st.juntando ? [] : itemList(st.pessoas, (p) => ({ nome: p.nome, valor: p.ultimas4, texto: `${p.ultimas4}`, detalhe: `antes, ${p.antes4}`, semanas: p.semanas, ruim: fell(p.ultimas4, p.antes4) })),
      vazio: st.juntando ? `O gráfico aparece com 2 semanas de histórico.` : "Ninguém escreveu nas últimas 8 semanas.",
    });
  return out;
}

/** O último dia com alguma folha escrita na casa (as datas das folhas e o registro), "" sem nenhum: o «diário parado». */
export function lastWrittenDay(data, hist) {
  let t = 0;
  for (const p of (data && data.pages) || []) t = Math.max(t, Number(p.updated) || 0, Number(p.created) || 0);
  let d = t ? toIsoDay(t) : "";
  for (const [day] of histOk(hist).edicoes) if (day > d) d = day;
  return d;
}

/**
 * Os lembretes dos próximos 7 dias: quantas vezes algo abre sozinho na casa toda no resto de hoje (o que ainda não passou, como o passou do
 * lembretes_hoje) e nos 6 dias seguintes (todo dia igual: o dayReminders), e os próximos blocos, cada um uma vez, com a hora: {valor, porDia,
 * proximos: [{bloco, hora, amanha}]}.
 */
export function reminders7Days(data, now = Date.now()) {
  const day = dayReminders(data);
  const min = minutesOf(new Date(now));
  const today = day.filter((e) => e.min >= min);
  const names = new Map(((data && data.blocks) || []).map((b) => [b.id, String(b.name || "").replace(/\s+/g, " ").trim().slice(0, 60) || "(sem nome)"]));
  const upcoming = [];
  const seenItems = new Set();
  for (const [e, tomorrow] of [...today.map((e) => [e, false]), ...day.map((e) => [e, true])]) {
    if (upcoming.length >= NEXT_ONES) break;
    if (seenItems.has(e.block)) continue;
    seenItems.add(e.block);
    upcoming.push({ bloco: names.get(e.block), hora: fmtMin(e.min), amanha: tomorrow });
  }
  return { valor: today.length + (REMINDER_DAYS - 1) * day.length, porDia: day.length, proximos: upcoming };
}

/**
 * A ferramenta indicadores do CorrerIA (os gráficos da família: saúde da casa, carga por pessoa, o que piorou no mês): os sinais de agora (itens),
 * até 12 meses (mensal), por pessoa (com Controle por pessoa) e, com graficos, as séries de cada gráfico da tela, pequenas (até 24 pontos), só com
 * números e os nomes das pessoas: nada do texto das folhas.
 */
export function memoriaIndicators(data, hist, { now = Date.now(), graficos: charts = false } = {}) {
  const app = (data && data.app) || {};
  const ownersOn = app.owners_off !== true;
  const st = memoriaChartStats(data, { now, ownersOn, hist });
  const H = histOk(hist);
  const r = st.resumo;
  const h = st.habito;
  const today = toIsoDay(now);
  const items = [
    {
      id: "blocos_parados_60d",
      titulo: `Blocos parados ${r.paradosMais}`,
      valor: r.parados,
      unidade: "blocos",
      sinal: r.parados ? "ruim" : "bom",
      detalhe: st.parados.length ? `${plural(st.parados.length, "bloco", "blocos")} sem escrita ${r.paradosDesde}; o mais antigo, ${st.parados[0].dias} dias` : `nenhum bloco sem escrita ${r.paradosDesde}`,
    },
    {
      id: "dias_sem_escrever",
      titulo: "Dias sem escrever",
      valor: h.diasSemEscrever == null ? 0 : h.diasSemEscrever,
      unidade: "dias",
      sinal: h.diasSemEscrever == null ? "neutro" : h.diasSemEscrever >= NO_BAD_WRITING ? "ruim" : "bom",
      detalhe: h.ultimoDia ? `última escrita em ${h.ultimoDia.split("-").reverse().join("/")}; ${NO_BAD_WRITING} dias ou mais é diário parado` : "nenhuma folha escrita",
    },
    {
      id: "checklists_abertos_30d",
      titulo: `Itens sem marcar há ${STALE_ITEM} dias ou mais`,
      valor: r.itensVelhos,
      unidade: "itens",
      sinal: r.itensVelhos ? "ruim" : "bom",
      detalhe: `${plural(st.abertos.length, "item aberto", "itens abertos")} ao todo`,
    },
    {
      id: "abrem_sem_escrita",
      titulo: "Blocos que abrem sozinhos sem escrita",
      valor: r.abremSemEscrita,
      unidade: "blocos",
      sinal: r.abremSemEscrita ? "ruim" : "bom",
      detalhe: `sem nada escrito nem marcado nas últimas ${TIMES} vezes que abriram`,
    },
    {
      id: "edicoes_semana",
      titulo: "Folhas escritas ou mudadas em 7 dias",
      valor: h.semana,
      unidade: "folhas",
      sinal: h.semana > h.semanaAntes ? "bom" : h.semana < h.semanaAntes ? "ruim" : "neutro",
      detalhe: `nos 7 dias de antes, ${h.semanaAntes}`,
    },
  ];
  // O que vem (os de hoje, um a um, na ferramenta lembretes_hoje); para o «O que vence logo» do CorrerIA
  const remindersIn = reminders7Days(data, now);
  items.push({
    id: "lembretes_7_dias",
    titulo: `Lembretes nos próximos ${REMINDER_DAYS} dias`,
    valor: remindersIn.valor,
    unidade: "lembretes",
    sinal: "neutro",
    detalhe: remindersIn.porDia
      ? `${remindersIn.porDia} por dia; a seguir: ${remindersIn.proximos.map((p) => `${p.bloco} ${p.amanha ? "amanhã " : ""}às ${p.hora}`).join(", ")}`
      : "nada abre sozinho",
  });
  const monthSince = H.desde.slice(0, 7);
  const done = {};
  for (const e of Object.values(H.checks)) if (Array.isArray(e) && typeof e[1] === "string") done[e[1].slice(0, 7)] = (done[e[1].slice(0, 7)] || 0) + 1;
  const newList = {};
  for (const p of (data && data.pages) || []) {
    const ym = toIsoDay(Number(p.created) || Number(p.updated) || 0).slice(0, 7);
    newList[ym] = (newList[ym] || 0) + 1;
  }
  const monthly = [];
  const base = new Date(now);
  for (let i = 11; i >= 0; i--) {
    const d = new Date(base.getFullYear(), base.getMonth() - i, 1);
    const month = `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
    const m = { mes: month, edicoes: h.porMes[month] || 0, folhas_novas: newList[month] || 0 };
    if (monthSince && month >= monthSince) m.checks_feitos = done[month] || 0;
    monthly.push(m);
  }
  while (monthly.length > 1 && !monthly[0].edicoes && !monthly[0].folhas_novas) monthly.shift();
  const out = { app: "memoria", em: today, itens: items, mensal: monthly };
  if (ownersOn && st.pessoas.length) {
    out.pessoas = {};
    for (const p of st.pessoas) out.pessoas[p.nome] = { edicoes_semana: p.semanas[7], edicoes_4_semanas: p.ultimas4 };
  }
  if (charts) {
    const series = {
      parados: st.parados.slice(0, 24).map((p) => p.dias),
      habito: h.semanas.map((col) => col.filter((c) => c && c.n).length),
      checklists: st.abertos.slice(0, 24).map((x) => x.dias),
      ritmo: st.ritmo.map((m) => ({ mes: m.ym, n: m.folhas })),
      pessoas: st.juntando ? [] : st.pessoas.slice(0, 8).map((p) => ({ nome: p.nome, semanas: p.semanas })),
    };
    out.graficos = memoryCards(st, { ownersOn }).map((c) => ({ id: c.id, titulo: c.titulo, pergunta: c.pergunta, sinal: c.sinal, nota: (c.juntando ? c.vazio : c.sub) || c.vazio || "", serie: series[c.id] }));
  }
  return out;
}

/**
 * Os cartões do Relatório na ordem de sempre, os dos Gráficos e, no fim, as folhas de cada bloco. A ordem e os escondidos ficam nos ajustes do app
 * (relatorio_ordem, relatorio_ocultos), à parte dos Gráficos, para todos da casa; a tela e o PDF saem iguais.
 */
export const CARDS_OF_REPORT = ["resumo", "parados", "habito", "checklists", "ritmo", "pessoas", "blocos"];

/** Todos escondidos na Ordem dos cartões: a frase dos Gráficos e do Relatório. */
export const ALL_HIDDEN = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.";

/** A ordem guardada primeiro (sem repetir e sem os que não existem mais); um cartão que ela não tem, um novo, no fim. */
export function orderOfCards(stored, allItems) {
  const stays = (Array.isArray(stored) ? stored : []).filter((id, i, a) => allItems.includes(id) && a.indexOf(id) === i);
  return [...stays, ...allItems.filter((id) => !stays.includes(id))];
}

/** Os cartões à vista no Relatório, na ordem: os que a tela pede (pedidos) ou os dos ajustes do app. */
export function reportCards(app = {}, requests = null) {
  if (Array.isArray(requests)) return requests.filter((id, i, a) => CARDS_OF_REPORT.includes(id) && a.indexOf(id) === i);
  const hiddenItems = new Set(app.relatorio_ocultos || []);
  return orderOfCards(app.relatorio_ordem, CARDS_OF_REPORT).filter((id) => !hiddenItems.has(id));
}
