// «Quantos remédios levar na viagem»: de cada pessoa e de cada pet, as doses que caem entre a saída e a volta, as de reserva (as dos dias depois da
// volta, se ela atrasar) e se o que há em casa chega até lá. As doses são as da agenda, uma por uma: os dias da semana, a cada N dias, o tratamento
// que acaba no meio e a viagem que começa à tarde já vêm certos dela. Quem não tem dose na viagem e só se toma uma vez ou outra entra sem número. O
// que já foi para a mala fica em store.data.malas, pela chave da viagem («cal|uid», «cal|uid|vez» numa série, ou «fora», os Dias fora). A tela, a
// prévia e a ferramenta usam este arquivo: nada do Node aqui.
import { cleanAway, foldText, parseKind, ymdOf } from "./kinds.js";
import { quantoSai, quantoTexto } from "./medicine-stock.js";
import { diaDe } from "../data/series.js";

export const RESERVAS = [0, 1, 2, 3]; // dias, em botões; o Outro vai até o RESERVA_MAX
export const RESERVA = 2;
export const RESERVA_MAX = 30;
export const FORA = "fora"; // a chave dos Dias fora de Mais › Família
export const FICA = 7; // dias depois da volta em que o marcado continua guardado
const AVULSO = 90; // dias: o remédio que se tomou uma vez, há até tanto tempo
const GOTAS = 20; // em 1 ml, mais ou menos (a dica do Tenho em casa)
const NOITE = 12 * 3600000; // a festa que passa da meia-noite não é viagem
const LONGE = 800; // dias à frente que o app lê da agenda (o AHEAD_DAYS do home.js)
const MAX_MALAS = 40;
const DIA = 86400000;
const EPS = 0.01;
const DIA_RE = /^\d{4}-\d{2}-\d{2}$/;
const coded = (code, message) => Object.assign(new Error(message), { code });
const mil = (n) => Math.round(n * 1000) / 1000;

const doDia = (s, n = 0) => {
  const [a, m, d] = s.split("-").map(Number);
  return new Date(a, m - 1, d + n);
};
const meiaNoite = (ms) => doDia(ymdOf(new Date(ms))).getTime();

/** De quando até quando: {de, ate} em ms (o ate é a hora da volta), quantos dias a viagem pega e o último deles. */
export function periodoDe(start, end) {
  const diaTodo = DIA_RE.test(start);
  const ms = (s) => (DIA_RE.test(s) ? doDia(s).getTime() : Date.parse(s));
  const de = ms(start);
  const ate = Math.max(ms(end) || 0, de);
  const ultimo = ate > de ? ate - 1 : de;
  return { de, ate, diaTodo, dias: Math.round((meiaNoite(ultimo) - meiaNoite(de)) / DIA) + 1, ultimo: ymdOf(new Date(ultimo)) };
}

/** Dois dias ou mais, com uma noite fora. */
export const eViagem = ({ de, ate, dias }) => dias >= 2 && ate - de >= NOITE;

/**
 * As doses da viagem, por remédio e por quem toma. occurrences: as do home.occurrences(); chaveDe(nome, quem): a do ai/medicine-info.js.
 * itens: {chave, nome, quem, un, uns, doses, qtd (null: a dose não diz quantos saem), reserva: com 1, 2… 30 dias, [doses, qtd];
 * casa: {tem, antes: o que se toma até a saída, resto: o que falta tomar na viagem}}. avulsos: os de vez em quando.
 */
export function contaDaMala({ occurrences, checks = {}, estoque = {}, chaveDe, de, ate, now = Date.now() }) {
  const hoje = meiaNoite(now);
  const grupos = new Map();
  for (const o of occurrences) {
    const nome = o.k.kind === "remedio" ? String(o.raw.summary || "").trim() : "";
    if (!nome) continue;
    const chave = chaveDe(nome, o.k.who);
    const e = estoque[chave];
    let g = grupos.get(chave);
    if (!g) grupos.set(chave, (g = { chave, nome, quem: o.k.who || "", e, serie: false, perto: false, unidades: new Map(), certo: true, doses: 0, qtd: 0, reserva: [], antes: 0, resto: 0 }));
    if (o.raw.rrule || o.raw.recurrence_id) g.serie = true;
    else if (o.start >= now - AVULSO * DIA && o.start < de) g.perto = true;
    // a dose do dia todo do dia da saída vai na mala, também quando a viagem começa à tarde
    const saida = o.allDay ? meiaNoite(de) : de;
    const na = o.start >= saida && o.start < ate;
    const dia = o.start >= ate ? Math.floor((o.start - ate) / DIA) : -1; // qual dia da reserva
    const antes = o.start >= hoje && o.start < saida;
    if (!na && !antes && !(dia >= 0 && dia < RESERVA_MAX)) continue;
    const sai = quantoSai(o.k.dose);
    const n = sai ? sai.n : e ? e.sai || 1 : 0;
    if (!n) g.certo = false;
    if (sai && sai.un) g.unidades.set(sai.un, sai.uns);
    if (na) {
      g.doses++;
      g.qtd += n;
    }
    if (dia >= 0) {
      const r = (g.reserva[dia] = g.reserva[dia] || [0, 0]);
      r[0]++;
      r[1] += n;
    }
    if (o.start < hoje || checks[o.key]) continue;
    if (antes) g.antes += n;
    else if (na) g.resto += n;
  }
  const itens = [];
  const avulsos = [];
  for (const { chave, nome, quem, e, serie, perto, unidades, certo, ...g } of grupos.values()) {
    if (!g.doses && !serie && !g.reserva.length) {
      if (perto) avulsos.push({ chave, nome, quem });
      continue;
    }
    // «1 comprimido» de manhã e «5 ml» à noite não se somam: só as doses
    const somam = certo && unidades.size < 2;
    const [un = "", uns = ""] = [...unidades][0] || [];
    const soma = [0, 0];
    const reserva = Array.from({ length: RESERVA_MAX }, (_, i) => {
      const [d, q] = g.reserva[i] || [0, 0];
      soma[0] += d;
      soma[1] = mil(soma[1] + q);
      return [soma[0], somam ? soma[1] : null];
    });
    if (!g.doses && !soma[0]) continue; // nada na viagem nem perto dela
    itens.push({ chave, nome, quem, un: somam ? un : "", uns: somam ? uns : "", doses: g.doses, qtd: somam ? mil(g.qtd) : null, reserva, casa: somam && e ? { tem: e.tem, antes: mil(g.antes), resto: mil(g.resto) } : null });
  }
  const porNome = (a, b) => a.nome.localeCompare(b.nome, "pt-BR");
  return { itens: itens.sort(porNome), avulsos: avulsos.sort(porNome) };
}

/**
 * O que levar de um remédio, com os dias de reserva: {doses, dosesReserva, leva, reserva, total, un, uns} e, com o que há em casa
 * contado, {naSaida (menos que zero: acaba antes), falta}. O leva vem na unidade da dose; sem ela, em doses.
 */
export function contaDo(x, dias) {
  const [rd, rq] = dias > 0 ? x.reserva[Math.min(dias, RESERVA_MAX) - 1] : [0, 0];
  const emDoses = x.qtd == null || (!x.un && x.qtd === x.doses && rq === rd);
  const [leva, reserva] = emDoses ? [x.doses, rd] : [x.qtd, rq];
  const nomes = emDoses ? { un: "dose", uns: "doses" } : x.un ? { un: x.un, uns: x.uns } : { un: "unidade", uns: "unidades" };
  const c = { doses: x.doses, dosesReserva: rd, leva, reserva, total: mil(leva + reserva), ...nomes };
  if (!x.casa) return c;
  const naSaida = mil(x.casa.tem - x.casa.antes);
  return { ...c, antes: x.casa.antes, naSaida, falta: Math.max(0, Math.ceil(x.casa.resto + rq - naSaida - EPS)) };
}

/** «20 comprimidos, e 4 de reserva», «30 comprimidos em 20 doses», «10 doses», «1 comprimido de reserva», «200 gotas em 20 doses (cerca de 10 ml)». */
export function levaTexto(c) {
  const ml = c.un === "gota" ? ` (cerca de ${quantoTexto(Math.ceil(c.total / GOTAS))} ml)` : "";
  if (!c.leva) return `${quantoTexto(c.reserva, c)} de reserva${ml}`;
  const em = c.un !== "dose" && c.leva !== c.doses ? ` em ${quantoTexto(c.doses, { un: "dose", uns: "doses" })}` : "";
  return `${quantoTexto(c.leva, c)}${em}${c.reserva ? `, e ${quantoTexto(c.reserva)} de reserva` : ""}${ml}`;
}

/** O líquido diz a unidade («60 ml»); do comprimido, da cápsula e das doses, só o número. */
const conta = (n, c) => quantoTexto(n, ["ml", "gota"].includes(c.un) ? c : undefined);

/** «Em casa na saída: 12» ou «Acaba antes da saída»; "" quando ninguém conta o que há em casa. */
export const casaTexto = (c) => (c.naSaida == null ? "" : c.naSaida < -EPS ? "Acaba antes da saída" : `Em casa${c.antes ? " na saída" : ""}: ${conta(Math.max(0, c.naSaida), c)}`);

/** «Faltam 12», «Falta 1», «Faltam 140 ml até a volta»; "" quando o que há em casa chega. */
export const faltamTexto = (c) => (!c.falta ? "" : `${c.falta === 1 ? "Falta" : "Faltam"} ${conta(c.falta, c)}${c.naSaida < -EPS ? " até a volta" : ""}`);

/** Quem vai, ao abrir: a pessoa do calendário (e o que está sem pessoa); se ela não toma nada, ou o calendário é da casa, todos. */
export function quemComeca(pessoas, dono = "") {
  const dele = pessoas.filter((p) => dono && foldText(p.nome) === foldText(dono));
  return (dele.length ? pessoas.filter((p) => !p.nome || dele.includes(p)) : pessoas).map((p) => p.nome);
}

/** Já foi para a mala? Só enquanto o que está nela chega: com mais dias de viagem ou de reserva, falta de novo. */
export const naMala = (mala, chave, total = 0) => mala.na[chave] != null && total <= mala.na[chave] + EPS;

/** A lista como a tela mostra. v: o ver do Malas; dono: a pessoa do calendário. {quem, pessoas: [{nome, pet, itens: [{…, conta, na}]}], avulsos}. */
export function montaMala(v, dono = "") {
  const { reserva, quem: ditos } = v.mala;
  const vai = ditos && v.pessoas.length > 1 ? v.pessoas.filter((p) => ditos.some((n) => foldText(n) === foldText(p.nome))).map((p) => p.nome) : quemComeca(v.pessoas, dono);
  const de = (l, nome) => l.filter((x) => foldText(x.quem) === foldText(nome));
  return {
    quem: vai,
    pessoas: v.pessoas.filter((p) => vai.includes(p.nome) && de(v.itens, p.nome).length).map((p) => ({
      ...p,
      itens: de(v.itens, p.nome).map((x) => ({ ...x, conta: contaDo(x, reserva) })).filter((x) => x.conta.total > 0).map((x) => ({ ...x, na: naMala(v.mala, x.chave, x.conta.total) })),
    })),
    avulsos: v.avulsos.filter((x) => vai.some((n) => foldText(n) === foldText(x.quem))).map((x) => ({ ...x, na: naMala(v.mala, x.chave) })),
  };
}

/** O texto do Copiar a lista. quando: «Praia, 22 jan a 30 jan». */
export function textoDaMala(m, quando) {
  const l = [`Remédios da viagem: ${quando}`];
  for (const p of m.pessoas.filter((x) => x.itens.length)) l.push("", p.nome || "Sem pessoa", ...p.itens.map((x) => `- ${x.nome}: ${levaTexto(x.conta)}`));
  if (m.avulsos.length) l.push("", "De vez em quando: leve também", ...m.avulsos.map((x) => `- ${x.nome}${x.quem ? ` (${x.quem})` : ""}`));
  return l.join("\n");
}

const nomes = (l) => [...new Set(l.map((n) => String(n == null ? "" : n).replace(/\s+/g, " ").trim().slice(0, 40)))].slice(0, 30);
const reservaOk = (n) => Number.isInteger(n) && n >= 0 && n <= RESERVA_MAX;
const daChave = (k) => k === FORA || (k.length <= 700 && /^calendar\.[a-z0-9_]+\|./.test(k));

/** O que está nos dados, conferido: {chave da viagem: {de?, ate (os dias), vez?, quem?, reserva, na: {remédio: quantos foram para a mala}}}. */
export function limpaMalas(raw) {
  const out = {};
  for (const [k, m] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX_MALAS)) {
    if (!daChave(k) || !m || typeof m !== "object" || !DIA_RE.test(m.ate || "") || !DIA_RE.test(m.de || "")) continue;
    const na = Object.entries(m.na && typeof m.na === "object" ? m.na : {}).filter(([c, n]) => /^[^|]{1,120}\|[^|]{0,40}$/.test(c) && Number.isFinite(n) && n >= 0);
    out[k] = { de: m.de, ate: m.ate, ...(m.vez === true ? { vez: true } : {}), ...(Array.isArray(m.quem) ? { quem: nomes(m.quem) } : {}), reserva: reservaOk(m.reserva) ? m.reserva : RESERVA, na: Object.fromEntries(na.slice(0, 300)) };
  }
  return out;
}

export class Malas {
  /** home: a agenda lida, as pessoas, e o achar de um compromisso pela chave (services/preparations.js). */
  constructor({ store, log, home, chaveDe }) {
    Object.assign(this, { store, log, home, chaveDe });
  }

  get todas() {
    return this.store.data.malas;
  }

  agora() {
    return Date.now();
  }

  ligado() {
    return this.store.data.app.mala_on === true;
  }

  /** Para a tela: o que já foi para cada mala; desligado, nada. */
  indice() {
    return this.ligado() ? { ...this.todas } : {};
  }

  /** Os Dias fora de Mais › Família, como uma viagem; null sem eles. */
  fora() {
    const a = cleanAway(this.store.data.app.away);
    return a ? { chave: FORA, nome: a.ferias ? "Férias" : "Dias fora", start: a.from, end: ymdOf(doDia(a.to, 1)) } : null;
  }

  /** Um compromisso, como o calendário o tem. */
  doEvento(cal, raw) {
    if (!raw || !raw.uid || Number.isNaN(Date.parse(raw.start))) throw coded("not_found", "Não achei na agenda. Feche e abra de novo.");
    if (parseKind(raw.description)) throw coded("invalid_format", "Os Remédios da viagem são só dos compromissos.");
    return { chave: `${cal}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}`, vez: !!raw.recurrence_id, nome: String(raw.summary || "").trim() || "Viagem", start: raw.start, end: raw.end };
  }

  /** O que está guardado desta viagem. Outras férias, que não se encontram com as guardadas, começam do zero. */
  da(v, p) {
    const m = v.chave && this.todas[v.chave];
    const vale = m && !(v.chave === FORA && (m.ate < diaDe(v.start) || m.de > p.ultimo));
    return { quem: null, reserva: RESERVA, na: {}, ...(vale ? m : {}) };
  }

  confere(v) {
    if (!this.ligado()) throw coded("mala_off", "Ligue os Remédios da viagem em Mais › Configurações › Opções › Família.");
    if (!v) throw coded("not_found", "Os Dias fora saíram. Marque de novo em Mais › Família.");
    const p = periodoDe(v.start, v.end);
    if (p.ate <= this.agora()) throw coded("passou", "Esta viagem já passou.");
    if (p.ate > this.agora() + (LONGE - RESERVA_MAX) * DIA) throw coded("longe", "Essa viagem está longe demais: a conta vai até 2 anos à frente.");
    return p;
  }

  /** v: o fora(), o doEvento(…) ou {nome, start, end}. Tudo o que a janela e a ferramenta mostram (montaMala). */
  ver(v) {
    const p = this.confere(v);
    const { itens, avulsos } = contaDaMala({ occurrences: this.home.occurrences(), checks: this.store.data.checks, estoque: this.store.data.estoque, chaveDe: this.chaveDe, de: p.de, ate: p.ate, now: this.agora() });
    // as pessoas na ordem de Mais › Família; quem não está lá, no fim; e o que está sem pessoa
    const casa = (this.home.index && this.home.index.people) || [];
    const lugar = (n) => (n ? casa.findIndex((x) => foldText(x.name) === foldText(n)) : -1);
    const quem = new Map([...itens, ...avulsos].map((x) => [foldText(x.quem), x.quem]));
    const pessoas = [...quem.values()].map((nome) => ({ nome, i: nome ? (lugar(nome) + 1 || 900) : 999 })).sort((a, b) => a.i - b.i || a.nome.localeCompare(b.nome, "pt-BR"));
    const { quem: ditos, reserva, na } = this.da(v, p);
    return {
      chave: v.chave || "", nome: v.nome, ...p,
      pessoas: pessoas.map(({ nome }) => ({ nome, pet: !!(casa[lugar(nome)] || {}).pet })), itens, avulsos,
      mala: { quem: ditos, reserva, na: { ...na } },
      sem_resposta: [...this.home.tracked.keys()].filter((cal) => !this.home.leu(cal)),
    };
  }

  /** O que a pessoa mudou na janela: quem vai, a reserva, ou um remédio que foi para a mala (total: quantos) ou saiu dela (null). */
  guarda(v, { quem, reserva, item, total } = {}) {
    const p = this.confere(v);
    const { quem: era, reserva: r, na } = this.da(v, p);
    const m = { de: diaDe(v.start), ate: p.ultimo, ...(v.vez ? { vez: true } : {}), quem: quem === undefined ? era : quem, reserva: reserva === undefined ? r : reserva, na: { ...na } };
    if (!reservaOk(m.reserva)) throw coded("invalid_format", `Reserva: de 0 a ${RESERVA_MAX} dias.`);
    if (item) {
      delete m.na[item];
      if (total != null) m.na[item] = total;
    }
    const { [v.chave]: certa } = limpaMalas({ [v.chave]: m });
    delete this.todas[v.chave];
    this.todas[v.chave] = certa;
    for (const velha of Object.keys(this.todas).slice(0, -MAX_MALAS)) delete this.todas[velha];
    if (v.chave !== FORA) this.home.agenda.segue(v.chave.slice(0, v.chave.indexOf("|")));
    this.store.save();
    this.home.changed();
    return { quem: null, ...certa };
  }

  /** A mala da viagem que acabou há mais de uma semana sai; a da que mudou para mais tarde fica (a cada vez que o índice é refeito). */
  arruma() {
    if (this.home.quieto) return;
    const limite = ymdOf(doDia(ymdOf(new Date(this.agora())), -FICA));
    let foi = false;
    for (const [k, m] of Object.entries(this.todas)) {
      if (m.ate >= limite) continue;
      const raw = k === FORA ? null : this.home.preparos.evento(k, { vez: m.vez, data: m.ate });
      if (raw === undefined) continue; // o calendário não respondeu
      const p = raw && periodoDe(raw.start, raw.end);
      if (p && p.ultimo > m.ate) Object.assign(m, { de: diaDe(raw.start), ate: p.ultimo });
      else delete this.todas[k];
      foi = true;
    }
    if (foi) this.store.save();
  }
}
