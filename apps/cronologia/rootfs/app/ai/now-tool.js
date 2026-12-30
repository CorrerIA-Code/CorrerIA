// A ferramenta agora: a definição e as linhas da família, que só vão a quem pede (o CorrerIA que sabe esconder com a Visita).
import { listNamesOf, pendingItems as pendingVaccines } from "../services/vaccine-rules.js";
import { docName, pendingItems as pendingDocuments, situation } from "../services/document-rules.js";

export const NOW_TOOL = {
  nome: "agora",
  titulo: "O que vale agora",
  grava: false,
  descricao:
    "Em poucas linhas, o que precisa de atenção agora: os avisos de perigo do tempo, os remédios atrasados e os da hora, as rotinas de hoje que faltam, as contas atrasadas ou que vencem hoje, a manutenção vencida e os compromissos que ainda vêm hoje, as atrasadas primeiro; no fim, a rotina mais esquecida; e o placar. Para os detalhes e os ids, use cronologia_resumo.",
  entrada: {
    type: "object",
    properties: { familia: { type: "boolean", description: "true: também as vacinas atrasadas e os documentos vencidos de cada pessoa e pet." } },
    required: [],
    additionalProperties: false,
  },
};

const YESTERDAY = -1;

/** As vacinas atrasadas e os documentos vencidos de cada um, como no Agora: [{texto, detalhe, tom, tipo}]. today: AAAA-MM-DD. */
export function lateFamilyRows({ vacinas: vaccines, documentos: documents, people } = {}, today) {
  const late = (tipo, texto, detalhe) => ({ texto, detalhe, tom: "atrasado", tipo });
  const doses = vaccines && vaccines.on ? pendingVaccines(people, today, YESTERDAY) : [];
  const docs = documents && documents.on ? pendingDocuments(people, today, YESTERDAY) : [];
  return [
    ...doses.map((x) => late("vacina", listNamesOf(x.doses), `${x.doses.length === 1 ? "vacina atrasada" : "vacinas atrasadas"} · ${x.quem}`)),
    ...docs.flatMap((x) => x.docs.map((d) => late("documento", docName(d), `${situation(d, today).texto} · ${x.quem}`))),
  ];
}
