// O que cada pessoa da casa não pode comer. Fica em app.people[nome].alergias (os ids) e .alergia_outra (o que ela escreveu), e vai no
// integracao.json para o EconomIA 1.163.0, que avisa na lista de compras. Os alimentos vêm da tabela shared/tables/allergens.json:
// os da RDC 727/2022 da Anvisa (o «Alérgicos: contém» do rótulo), mais o glúten e a lactose. O EconomIA usa a mesma.
import bundled from "../tables/allergens.json" with { type: "json" };

export let ALERGIAS = [];
/** Os ids, sempre a mesma lista: a ferramenta da IA guarda ela. */
export const IDS = [];

/** Passa a usar estes alimentos: [{id, nome, icone}]; sem eles, os que vieram com o módulo. */
export function useAllergens(rows) {
  ALERGIAS = (rows || bundled.data.alergias).map((x) => [x.id, x.nome, x.icone]);
  IDS.splice(0, IDS.length, ...ALERGIAS.map(([id]) => id));
}
useAllergens();

/** A tabela baixada confere? Nenhum dos que vieram com o módulo pode faltar: sumiria do que a pessoa marcou. */
export function checkAllergens(data) {
  const rows = data && data.alergias;
  if (!Array.isArray(rows) || rows.length > 40 || !rows.every((x) => x && /^[a-z]{2,20}$/.test(x.id) && /^[a-z0-9-]{2,30}$/.test(x.icone) && typeof x.nome === "string" && x.nome.trim() && x.nome.length <= 30)) throw new Error("alergias: um alimento");
  const ids = new Set(rows.map((x) => x.id));
  if (ids.size !== rows.length || bundled.data.alergias.some((x) => !ids.has(x.id))) throw new Error("alergias: falta um alimento ou há um repetido");
}
/** O que a tela precisa. */
export const allergensForScreen = () => ALERGIAS.map(([id, nome, icone]) => ({ id, nome, icone }));

const linha = (v) => String(v == null ? "" : v).replace(/\s+/g, " ").trim();

/** O que a pessoa escreveu em Outra, um por vírgula: até 5, de 3 a 30 letras. */
export const outras = (v) => [...new Set(String(v || "").split(/[,;\n]/).map((x) => linha(x).slice(0, 30)).filter((x) => x.length > 2))].slice(0, 5);

/** O que fica guardado: {alergias, alergia_outra}, sem o que está vazio. */
export function limpaAlergias(v) {
  const ids = IDS.filter((id) => Array.isArray(v && v.alergias) && v.alergias.includes(id));
  const outra = outras(v && v.alergia_outra);
  return { ...(ids.length ? { alergias: ids } : {}), ...(outra.length ? { alergia_outra: outra.join(", ") } : {}) };
}

/** «Leite, Glúten, Kiwi». */
export const nomesDe = (v) => {
  const l = limpaAlergias(v);
  return [...(l.alergias || []).map((id) => ALERGIAS.find((a) => a[0] === id)[1]), ...outras(l.alergia_outra)];
};

/** Para o integracao.json: só quem tem alguma. */
export const alergiasDaCasa = (people) =>
  Object.entries(people || {})
    .filter(([, v]) => v && !v.pet)
    .map(([nome, v]) => ({ nome, evita: limpaAlergias(v).alergias || [], outras: outras(v.alergia_outra) }))
    .filter((x) => x.evita.length || x.outras.length);
