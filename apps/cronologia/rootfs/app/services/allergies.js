// O que cada pessoa da casa não pode comer. Fica em app.people[nome].alergias (os ids) e .alergia_outra (o que ela escreveu), e vai no
// integracao.json para o EconomIA 1.163.0, que avisa na lista de compras. Os alimentos vêm da tabela shared/tables/allergens.json:
// os da RDC 727/2022 da Anvisa (o «Alérgicos: contém» do rótulo), mais o glúten e a lactose. O EconomIA usa a mesma.
import bundled from "../tables/allergens.json" with { type: "json" };
import { NAME } from "../shared/text-sizes.js";

export let ALLERGIES = [];
/** Os ids, sempre a mesma lista: a ferramenta da IA guarda ela. */
export const IDS = [];

/** Passa a usar estes alimentos: [{id, nome, icone}]; sem eles, os que vieram com o módulo. */
export function useAllergens(rows) {
  ALLERGIES = (rows || bundled.data.alergias).map((x) => [x.id, x.nome, x.icone]);
  IDS.splice(0, IDS.length, ...ALLERGIES.map(([id]) => id));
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
export const allergensForScreen = () => ALLERGIES.map(([id, name, iconName]) => ({ id, nome: name, icone: iconName }));

const row = (v) => String(v == null ? "" : v).replace(/\s+/g, " ").trim();

/** O que a pessoa escreveu em Outra, um por vírgula, de 3 letras ou mais: todos, porque uma alergia não some calada. */
export const otherOnes = (v) => [...new Set(String(v || "").split(/[,;\n]/).map((x) => row(x).slice(0, NAME)).filter((x) => x.length > 2))];

/** O que fica guardado: {alergias, alergia_outra}, sem o que está vazio. */
export function cleanAllergies(v) {
  const ids = IDS.filter((id) => Array.isArray(v && v.alergias) && v.alergias.includes(id));
  const another = otherOnes(v && v.alergia_outra);
  return { ...(ids.length ? { alergias: ids } : {}), ...(another.length ? { alergia_outra: another.join(", ") } : {}) };
}

/** «Leite, Glúten, Kiwi». */
export const listNamesOf = (v) => {
  const l = cleanAllergies(v);
  return [...(l.alergias || []).map((id) => ALLERGIES.find((a) => a[0] === id)[1]), ...otherOnes(l.alergia_outra)];
};

/** Para o integracao.json: só quem tem alguma. */
export const homeAllergies = (people) =>
  Object.entries(people || {})
    .filter(([, v]) => v && !v.pet)
    .map(([name, v]) => ({ nome: name, evita: cleanAllergies(v).alergias || [], outras: otherOnes(v.alergia_outra) }))
    .filter((x) => x.evita.length || x.outras.length);
