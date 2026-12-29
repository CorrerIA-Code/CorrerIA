// O que cada pessoa da casa não pode comer. Fica em app.people[nome].alergias (os ids) e .alergia_outra (o que ela escreveu), e vai no
// integracao.json para o EconomIA 1.163.0, que avisa na lista de compras. Os alimentos são os da RDC 727/2022 da Anvisa (o «Alérgicos: contém» do
// rótulo), mais o glúten e a lactose; os ids são os mesmos do allergy_rules.py do EconomIA.
export const ALERGIAS = [
  ["leite", "Leite", "milk"],
  ["lactose", "Lactose", "milk-off"],
  ["gluten", "Glúten", "wheat"],
  ["ovo", "Ovo", "egg"],
  ["amendoim", "Amendoim", "bean"],
  ["castanhas", "Castanhas", "nut"],
  ["soja", "Soja", "sprout"],
  ["peixe", "Peixe", "fish"],
  ["mar", "Frutos do mar", "shell"],
  ["gergelim", "Gergelim", "circle-dot"],
];
const IDS = ALERGIAS.map(([id]) => id);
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
