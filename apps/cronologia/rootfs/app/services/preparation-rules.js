// Os preparativos de um compromisso: as tarefas da festa, da viagem ou da volta às aulas, com o prazo contado para trás a partir do dia dele. Aqui,
// os modelos e as contas, que a tela e o servidor usam; quem põe no ResolvIA é o services/preparations.js.
import { foldText } from "./kinds.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export const [MAX_TASKS, MAX_MODELS, DAYS_LIMIT, MAX_DONE] = [PLENTY, PLENTY, 730, PLENTY];

/** Os modelos que já vêm prontos: cada tarefa com quantos dias antes. Mudou um, o mudado fica no lugar dele. */
export const PRESETS = {
  festa: {
    nome: "Festa",
    icone: "party-popper",
    tarefas: [["Fazer a lista de convidados", 30], ["Mandar os convites", 21], ["Comprar a decoração", 10], ["Encomendar o bolo e os doces", 7], ["Confirmar quem vem", 5], ["Comprar as bebidas", 2], ["Arrumar a casa", 1], ["Buscar o bolo e os doces", 0]],
  },
  viagem: {
    nome: "Viagem",
    icone: "plane",
    tarefas: [["Conferir os documentos", 30], ["Reservar onde ficar", 15], ["Combinar quem cuida da casa", 7], ["Separar os remédios", 5], ["Fazer o check-in", 2], ["Arrumar as malas", 1], ["Fechar a água e o gás", 0]],
  },
  aulas: {
    nome: "Volta às aulas",
    icone: "graduation-cap",
    tarefas: [["Comprar o material", 21], ["Provar o uniforme", 14], ["Etiquetar o material", 7], ["Combinar quem leva e quem busca", 5], ["Arrumar a mochila", 1]],
  },
};

const row = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, NAME);

/** As tarefas de um modelo, conferidas: [{nome, dias, fora?}]; fora: fica no modelo, mas não é desta vez. */
export function cleanTasks(l) {
  return (Array.isArray(l) ? l : [])
    .map((t) => (t && typeof t === "object" ? { nome: row(t.nome), dias: Number(t.dias), ...(t.fora === true ? { fora: true } : {}) } : { nome: "" }))
    .filter((t) => t.nome && Number.isInteger(t.dias) && t.dias >= 0 && t.dias <= DAYS_LIMIT)
    .slice(0, MAX_TASKS);
}

const ofReady = (p) => p.tarefas.map(([name, days]) => ({ nome: name, dias: days }));
/** A mais cedo primeiro; no mesmo dia, a ordem da pessoa. */
export const inOrder = (l) => [...l].sort((a, b) => b.dias - a.dias);

/** Os modelos da casa: {id: {nome, tarefas}}; o de um pronto (festa, viagem, aulas) é a versão que a casa mudou. */
export function cleanModels(raw) {
  const out = {};
  for (const [id, m] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {})) {
    const name = PRESETS[id] ? PRESETS[id].nome : row(m && m.nome);
    const tasks = cleanTasks(m && m.tarefas);
    if (!/^[a-z0-9]{2,20}$/.test(id) || !name || !tasks.length || Object.keys(out).length >= MAX_MODELS) continue;
    out[id] = { nome: name, tarefas: tasks };
  }
  return out;
}

/** Os modelos para escolher, os prontos primeiro: [{id, nome, icone, pronto, mudado, tarefas}]. */
export function modelsOf(home = {}) {
  return [
    ...Object.entries(PRESETS).map(([id, p]) => ({ id, nome: p.nome, icone: p.icone, pronto: true, mudado: !!home[id], tarefas: home[id] ? home[id].tarefas : ofReady(p) })),
    ...Object.entries(home).filter(([id]) => !PRESETS[id]).map(([id, m]) => ({ id, nome: m.nome, icone: "list-checks", pronto: false, mudado: false, tarefas: m.tarefas })),
  ];
}

/** O que a pessoa montou é o modelo pronto, sem mudar nada? */
export const sameAsReady = (id, tasks) => !!PRESETS[id] && JSON.stringify(inOrder(cleanTasks(tasks))) === JSON.stringify(inOrder(ofReady(PRESETS[id])));

const OF_NAME = [["festa", /anivers|festa|\bcha (de|da)\b|casamento|formatura|batizado|churrasco/], ["viagem", /viagem|viajar|\bferias\b|\bvoo\b|praia|excurs/], ["aulas", /volta as aulas|inicio das aulas|comeco das aulas|primeiro dia de aula/]];
/** O modelo que o nome do compromisso pede: «Aniversário do Davi», a Festa; "" quando ele não diz. */
export function suggestsModel(title, home = {}) {
  const t = foldText(title || "");
  const its = Object.entries(home).find(([id, m]) => !PRESETS[id] && t.includes(foldText(m.nome)));
  return its ? its[0] : (OF_NAME.find(([, re]) => re.test(t)) || [""])[0];
}

/** «no dia», «na véspera», «7 dias antes». */
export const daysBefore = (n) => (n === 0 ? "no dia" : n === 1 ? "na véspera" : `${n} dias antes`);

/** O dia n dias depois (ou antes, com n negativo) de um AAAA-MM-DD. */
export function sumDay(day, n) {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
export const betweenDays = (src, until) => Math.round((Date.parse(`${until}T12:00:00Z`) - Date.parse(`${src}T12:00:00Z`)) / 86400000);

/** O prazo de uma tarefa: contado para trás e nunca antes de hoje. */
export function dueDateOf(data, days, today) {
  const d = sumDay(data, -days);
  return d < today ? today : d;
}

const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
/** O que está nos dados, conferido: {modelos, feitos: {"cal|uid" ou "cal|uid|vez": {nome, data, modelo, lista, em, tarefas}}}. */
export function cleanPreps(raw) {
  const r = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
  const done = {};
  for (const [k, e] of Object.entries(r.feitos && typeof r.feitos === "object" && !Array.isArray(r.feitos) ? r.feitos : {}).slice(-MAX_DONE)) {
    if (!/^calendar\.[a-z0-9_]+\|./.test(k) || k.length > 700 || !e || !DAY_RE.test(e.data || "") || !/^todo\.[a-z0-9_]+$/.test(e.lista || "")) continue;
    const tasks = (Array.isArray(e.tarefas) ? e.tarefas : []).slice(0, MAX_TASKS).flatMap((t) => {
      const [right] = cleanTasks([t]);
      if (!right) return [];
      return [{
        nome: right.nome, dias: right.dias, prazo: DAY_RE.test(t.prazo || "") ? t.prazo : "",
        ...(typeof t.uid === "string" && t.uid ? { uid: t.uid.slice(0, 300) } : {}),
        ...(t.posta === true ? { posta: true } : {}),
        ...(t.feita === true ? { feita: true } : {}),
        ...(DAY_RE.test(t.para || "") ? { para: t.para } : {}),
        ...(Array.isArray(t.outras) ? { outras: t.outras.filter((u) => typeof u === "string").slice(0, 50) } : {}),
      }];
    });
    if (!tasks.length) continue;
    done[k] = {
      nome: row(e.nome), data: e.data, modelo: row(e.modelo), lista: e.lista, em: Number.isFinite(Date.parse(e.em)) ? e.em : new Date(0).toISOString(), tarefas: tasks,
      ...(e.vez === true ? { vez: true } : {}),
      ...(e.sumiu === true ? { sumiu: true } : {}),
      ...(e.tiradas === "pessoa" || e.tiradas === "evento" ? { tiradas: e.tiradas } : {}),
    };
  }
  return { modelos: cleanModels(r.modelos), feitos: done };
}
