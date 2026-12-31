// A lista que vai num sensor do Home Assistant: inteira, até o tamanho de atributos que ele guarda no histórico (home_assistant.atributos_bytes, na tabela
// service-limits). O que não couber é dito no atributo «mais». O mesmo do shared/python/sensor_lists.py.
export const SENSOR_LIMITS = "service-limits";
const SPAN = [1_024, 1_048_576]; // entre que valores o número da tabela faz sentido

/** O pedaço da tabela que os sensores usam; lança um erro. */
export function checkSensorLimits(data) {
  const most = data && data.home_assistant && data.home_assistant.atributos_bytes;
  if (!Number.isInteger(most) || most < SPAN[0] || most > SPAN[1]) throw new Error("o limite home_assistant.atributos_bytes");
}

/** Os atributos com a lista `key` do tamanho que cabe. table: o data da service-limits. */
export function fitList(attributes, key, table) {
  const rows = attributes[key];
  const cut = (n) => ({ ...attributes, [key]: rows.slice(0, n), ...(n < rows.length ? { mais: rows.length - n } : {}) });
  const fits = (n) => Buffer.byteLength(JSON.stringify(cut(n))) <= table.home_assistant.atributos_bytes;
  if (fits(rows.length)) return attributes;
  let low = 0;
  let high = rows.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (fits(middle)) low = middle;
    else high = middle - 1;
  }
  return cut(low);
}
