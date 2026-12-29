// Os documentos de cada pessoa e pet que vencem. Puro: a tela, o aviso, o cartão das Férias e as ferramentas usam as mesmas contas. O app guarda o
// nome e a validade, nunca o número; a foto fica nos Anexos (data/attached-files.js) e não sai da casa.
import { dataBR, diasAte } from "./vaccine-rules.js";

export const TIPOS = {
  habilitacao: { nome: "Habilitação", icone: "car" },
  passaporte: { nome: "Passaporte", icone: "book-open" },
  identidade: { nome: "Identidade", icone: "id-card" },
  visto: { nome: "Visto", icone: "plane" },
  seguro: { nome: "Seguro", icone: "shield" },
  outro: { nome: "Outro", icone: "file-text" },
};
const DO_PET = ["passaporte", "seguro", "outro"];
export const tiposDe = (pet) => (pet ? DO_PET : Object.keys(TIPOS));
/** Os que ganham um nome («Seguro do carro»); no Outro, ele é obrigatório. */
export const comNome = (t) => ["visto", "seguro", "outro"].includes(t);
/** A tela pede para renovar com tantos dias; o celular avisa nestes. */
export const ANTES = 30;
export const MARCOS = [90, 30, 0];
export const MAX_DOCS = 30;
export const CHAVE = "documento"; // a dos Anexos: «documento|<id>»
const FOLGA = 2; // o app desligado no dia do aviso: ele vale por mais dois (a marca de enviado dura 3 dias: store.js, prune)

/** AAAA-MM-DD de um dia que existe (30/02 não). */
export const diaCerto = (s) => typeof s === "string" && /^(19|20|21)\d{2}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(`${s}T12:00:00Z`)) && new Date(`${s}T12:00:00Z`).toISOString().slice(0, 10) === s;
const linha = (s, n = 60) => String(s || "").replace(/\s+/g, " ").trim().slice(0, n);

/** O que a tela manda, conferido: [{id, t, nome?, vence}]; vence "": não vence. */
export function limpaDocs(l) {
  const out = [];
  for (const d of Array.isArray(l) ? l : []) {
    if (!d || !/^d[a-z0-9]{4,12}$/.test(d.id) || !(d.t in TIPOS) || out.some((x) => x.id === d.id) || (d.vence !== "" && !diaCerto(d.vence))) continue;
    const nome = comNome(d.t) ? linha(d.nome) : "";
    if (d.t === "outro" && !nome) continue;
    out.push({ id: d.id, t: d.t, ...(nome ? { nome } : {}), vence: d.vence });
    if (out.length === MAX_DOCS) break;
  }
  return out;
}

export const nomeDoc = (d) => d.nome || TIPOS[d.t].nome;
/** {texto, cor}: «venceu em 05/01/2026», «vence em 12 dias», «vence em 10/03/2031»; a cor só no que pede uma ação. */
export function situacao(d, hoje) {
  if (!d.vence) return { texto: "não vence", cor: "" };
  const n = diasAte(d.vence, hoje);
  const texto = n < 0 ? `venceu em ${dataBR(d.vence)}` : n === 0 ? "vence hoje" : n === 1 ? "vence amanhã" : n <= 90 ? `vence em ${n}\u00a0dias` : `vence em ${dataBR(d.vence)}`;
  return { texto, cor: n < 0 ? "late" : n <= ANTES ? "perto" : "" };
}
/** Na ordem em que vencem; os que não vencem, no fim. */
export const emOrdem = (docs) => [...(docs || [])].sort((a, b) => (a.vence || "9").localeCompare(b.vence || "9") || nomeDoc(a).localeCompare(nomeDoc(b)));

/** A linha da pessoa em Mais › Família. */
export function resumoDocs(docs, hoje) {
  const l = emOrdem(docs);
  if (!l.length) return "Nenhum documento";
  const perto = l.filter((d) => situacao(d, hoje).cor);
  if (perto.length) return perto.length === 1 ? `${nomeDoc(perto[0])} ${situacao(perto[0], hoje).texto}` : `${nomeDoc(perto[0])} ${situacao(perto[0], hoje).texto} e mais ${perto.length - 1}`;
  return l.length === 1 ? `${nomeDoc(l[0])} ${situacao(l[0], hoje).texto}` : `${l.length} documentos`;
}

const gente = (people) => Object.entries(people || {}).filter(([, p]) => p && Array.isArray(p.docs) && p.docs.length);

/** O que venceu ou vence em até 30 dias, por pessoa: [{quem, pet, docs}], do mais urgente para o menos. */
export function pendentes(people, hoje, antes = ANTES) {
  return gente(people)
    .map(([quem, p]) => ({ quem, pet: !!p.pet, docs: emOrdem(p.docs).filter((d) => d.vence && diasAte(d.vence, hoje) <= antes) }))
    .filter((x) => x.docs.length)
    .sort((a, b) => a.docs[0].vence.localeCompare(b.docs[0].vence));
}

/** Os avisos do dia: [{quem, d, marco}], 90 e 30 dias antes e no dia. */
export function avisosDe(people, hoje) {
  const out = [];
  for (const [quem, p] of gente(people)) {
    for (const d of p.docs) {
      if (!d.vence) continue;
      const n = diasAte(d.vence, hoje);
      const marco = MARCOS.find((m) => n <= m && n >= m - FOLGA);
      if (marco !== undefined) out.push({ quem, d, marco });
    }
  }
  return out;
}

/**
 * O cartão das Férias: o passaporte e o visto que não valem até o fim da viagem. Só com um voo marcado: [{quem, d, texto}].
 * voos: [{data}]; volta: o último dia fora (ou "").
 */
export function daViagem(people, voos, volta, hoje) {
  const datas = (voos || []).map((v) => v.data).filter((x) => diaCerto(x) && x >= hoje).sort();
  if (!datas.length) return [];
  const fim = [datas[datas.length - 1], volta || ""].sort().pop();
  const out = [];
  for (const [quem, p] of gente(people)) {
    for (const d of emOrdem(p.docs)) {
      if (!["passaporte", "visto"].includes(d.t) || !d.vence || d.vence > fim) continue;
      const voo = datas.find((x) => x > d.vence);
      out.push({ quem, d, texto: d.vence < hoje ? situacao(d, hoje).texto : `vence em ${dataBR(d.vence)}, ${voo ? `antes do voo de ${dataBR(voo).slice(0, 5)}` : "antes da volta"}` });
    }
  }
  return out;
}

/** O documento pelo id, pelo tipo ou pelo nome, para a Conversa. */
export function achaDoc(docs, dito) {
  const dobra = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const x = dobra(dito);
  const l = docs || [];
  if (!x) return null;
  const iguais = l.filter((d) => dobra(nomeDoc(d)) === x || dobra(TIPOS[d.t].nome) === x || d.t === x);
  const partes = l.filter((d) => dobra(nomeDoc(d)).includes(x));
  return l.find((d) => d.id === dito) || (iguais.length === 1 ? iguais[0] : partes.length === 1 ? partes[0] : null);
}

/** O CNH de quem fala vira o tipo daqui. */
export function tipoDito(s) {
  const x = String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  if (x in TIPOS) return x;
  if (/^(cnh|carteira de motorista|carteira de habilitacao)$/.test(x)) return "habilitacao";
  if (/^(rg|cin|carteira de identidade)$/.test(x)) return "identidade";
  return "";
}

/** O id de um documento novo. */
export const novoId = () => `d${Math.random().toString(36).slice(2, 10).padEnd(4, "0")}`;
