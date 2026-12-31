// Os números que cada casa escolhe nas Configurações: o de início, a faixa que o campo aceita e, onde vale, o Sem limite, guardado como 0. A tela, a
// gravação e a IA usam a mesma tabela. O gêmeo do shared/python/house_numbers.py.
//
// A tabela: {a chave nas opções: {start, low, high, label, unit: [um, vários], unlimited: o nome do 0}}.

/** O número como fica guardado, ou null quando não vale. */
export const valid = (spec, value) => (Number.isInteger(value) && ((value >= spec.low && value <= spec.high) || (value === 0 && !!spec.unlimited)) ? value : null);
/** O número que vai ser guardado; fora da faixa, um Error que diz qual é. */
export const checked = (spec, value, key) => {
  if (valid(spec, value) === null) throw new Error(`${key}: ${rangeText(spec)}`);
  return value;
};
/** O número em uso: o escolhido ou, sem um que valha, o de início. 0 é sem limite. */
export const get = (table, options, key) => valid(table[key], (options || {})[key]) ?? table[key].start;
/** «30 dias», «1 dia», «Sem limite». */
export const text = (spec, value) => (value === 0 && spec.unlimited ? spec.unlimited : `${value} ${spec.unit[value === 1 ? 0 : 1]}`);
export const rangeText = (spec) => `De ${spec.low} a ${text(spec, spec.high)}${spec.unlimited ? `, ou 0 para «${spec.unlimited}»` : ""}.`;

/** Para a ferramenta que muda as opções: os campos dela, o que vale hoje e o que o pedido muda ([{key, value, text}]; fora da faixa, o erro do app). */
export const toolFields = (table) => Object.fromEntries(Object.entries(table).map(([key, spec]) => [key, { type: "integer", description: `${spec.label}. ${rangeText(spec)}` }]));
export const all = (table, options) => Object.fromEntries(Object.keys(table).map((key) => [key, get(table, options, key)]));
export const changes = (table, args, error = (message) => new Error(message)) =>
  Object.entries(table)
    .filter(([key]) => args[key] !== undefined)
    .map(([key, spec]) => {
      if (valid(spec, args[key]) === null) throw error(`${key}: ${rangeText(spec).toLowerCase()}`);
      return { key, value: args[key], text: `${spec.label}: ${text(spec, args[key])}` };
    });
