// Os preparativos de um compromisso: as tarefas da festa, da viagem ou da volta às aulas, com o prazo contado para trás a partir do dia dele. Aqui,
// os modelos e as contas, que a tela e o servidor usam; quem põe no ResolvIA é o services/preparations.js.
import { foldText } from "./kinds.js";

export const [MAX_TAREFAS, MAX_MODELOS, DIAS_MAX, MAX_FEITOS] = [40, 20, 365, 60];

/** Os modelos que já vêm prontos: cada tarefa com quantos dias antes. Mudou um, o mudado fica no lugar dele. */
export const PRONTOS = {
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

const linha = (s, n) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);

/** As tarefas de um modelo, conferidas: [{nome, dias, fora?}]; fora: fica no modelo, mas não é desta vez. */
export function limpaTarefas(l) {
  return (Array.isArray(l) ? l : [])
    .map((t) => (t && typeof t === "object" ? { nome: linha(t.nome, 200), dias: Number(t.dias), ...(t.fora === true ? { fora: true } : {}) } : { nome: "" }))
    .filter((t) => t.nome && Number.isInteger(t.dias) && t.dias >= 0 && t.dias <= DIAS_MAX)
    .slice(0, MAX_TAREFAS);
}

const doPronto = (p) => p.tarefas.map(([nome, dias]) => ({ nome, dias }));
/** A mais cedo primeiro; no mesmo dia, a ordem da pessoa. */
export const emOrdem = (l) => [...l].sort((a, b) => b.dias - a.dias);

/** Os modelos da casa: {id: {nome, tarefas}}; o de um pronto (festa, viagem, aulas) é a versão que a casa mudou. */
export function limpaModelos(raw) {
  const out = {};
  for (const [id, m] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {})) {
    const nome = PRONTOS[id] ? PRONTOS[id].nome : linha(m && m.nome, 40);
    const tarefas = limpaTarefas(m && m.tarefas);
    if (!/^[a-z0-9]{2,20}$/.test(id) || !nome || !tarefas.length || Object.keys(out).length >= MAX_MODELOS) continue;
    out[id] = { nome, tarefas };
  }
  return out;
}

/** Os modelos para escolher, os prontos primeiro: [{id, nome, icone, pronto, mudado, tarefas}]. */
export function modelosDe(casa = {}) {
  return [
    ...Object.entries(PRONTOS).map(([id, p]) => ({ id, nome: p.nome, icone: p.icone, pronto: true, mudado: !!casa[id], tarefas: casa[id] ? casa[id].tarefas : doPronto(p) })),
    ...Object.entries(casa).filter(([id]) => !PRONTOS[id]).map(([id, m]) => ({ id, nome: m.nome, icone: "list-checks", pronto: false, mudado: false, tarefas: m.tarefas })),
  ];
}

/** O que a pessoa montou é o modelo pronto, sem mudar nada? */
export const igualAoPronto = (id, tarefas) => !!PRONTOS[id] && JSON.stringify(emOrdem(limpaTarefas(tarefas))) === JSON.stringify(emOrdem(doPronto(PRONTOS[id])));

const DO_NOME = [["festa", /anivers|festa|\bcha (de|da)\b|casamento|formatura|batizado|churrasco/], ["viagem", /viagem|viajar|\bferias\b|\bvoo\b|praia|excurs/], ["aulas", /volta as aulas|inicio das aulas|comeco das aulas|primeiro dia de aula/]];
/** O modelo que o nome do compromisso pede: «Aniversário do Davi», a Festa; "" quando ele não diz. */
export function sugereModelo(titulo, casa = {}) {
  const t = foldText(titulo || "");
  const dela = Object.entries(casa).find(([id, m]) => !PRONTOS[id] && t.includes(foldText(m.nome)));
  return dela ? dela[0] : (DO_NOME.find(([, re]) => re.test(t)) || [""])[0];
}

/** «no dia», «na véspera», «7 dias antes». */
export const diasAntes = (n) => (n === 0 ? "no dia" : n === 1 ? "na véspera" : `${n} dias antes`);

/** O dia n dias depois (ou antes, com n negativo) de um AAAA-MM-DD. */
export function somaDia(dia, n) {
  const d = new Date(`${dia}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
export const entreDias = (de, ate) => Math.round((Date.parse(`${ate}T12:00:00Z`) - Date.parse(`${de}T12:00:00Z`)) / 86400000);

/** O prazo de uma tarefa: contado para trás e nunca antes de hoje. */
export function prazoDe(data, dias, hoje) {
  const d = somaDia(data, -dias);
  return d < hoje ? hoje : d;
}

const DIA_RE = /^\d{4}-\d{2}-\d{2}$/;
/** O que está nos dados, conferido: {modelos, feitos: {"cal|uid" ou "cal|uid|vez": {nome, data, modelo, lista, em, tarefas}}}. */
export function limpaPreparos(raw) {
  const r = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
  const feitos = {};
  for (const [k, e] of Object.entries(r.feitos && typeof r.feitos === "object" && !Array.isArray(r.feitos) ? r.feitos : {}).slice(-MAX_FEITOS)) {
    if (!/^calendar\.[a-z0-9_]+\|./.test(k) || k.length > 700 || !e || !DIA_RE.test(e.data || "") || !/^todo\.[a-z0-9_]+$/.test(e.lista || "")) continue;
    const tarefas = (Array.isArray(e.tarefas) ? e.tarefas : []).slice(0, MAX_TAREFAS).flatMap((t) => {
      const [certa] = limpaTarefas([t]);
      if (!certa) return [];
      return [{
        nome: certa.nome, dias: certa.dias, prazo: DIA_RE.test(t.prazo || "") ? t.prazo : "",
        ...(typeof t.uid === "string" && t.uid ? { uid: t.uid.slice(0, 300) } : {}),
        ...(t.posta === true ? { posta: true } : {}),
        ...(t.feita === true ? { feita: true } : {}),
        ...(DIA_RE.test(t.para || "") ? { para: t.para } : {}),
        ...(Array.isArray(t.outras) ? { outras: t.outras.filter((u) => typeof u === "string").slice(0, 50) } : {}),
      }];
    });
    if (!tarefas.length) continue;
    feitos[k] = {
      nome: linha(e.nome, 200), data: e.data, modelo: linha(e.modelo, 40), lista: e.lista, em: Number.isFinite(Date.parse(e.em)) ? e.em : new Date(0).toISOString(), tarefas,
      ...(e.vez === true ? { vez: true } : {}),
      ...(e.sumiu === true ? { sumiu: true } : {}),
      ...(e.tiradas === "pessoa" || e.tiradas === "evento" ? { tiradas: e.tiradas } : {}),
    };
  }
  return { modelos: limpaModelos(r.modelos), feitos };
}
