// O dia pela hora da casa, em AAAA-MM-DD, e de volta para uma data.
const twoDigits = (n) => String(n).padStart(2, "0");

/** Uma Date ou os milissegundos → "AAAA-MM-DD". */
export function toIsoDay(when) {
  const d = new Date(when);
  return `${d.getFullYear()}-${twoDigits(d.getMonth() + 1)}-${twoDigits(d.getDate())}`;
}

/** "AAAA-MM-DD", com ou sem a hora depois → a Date da meia-noite daquele dia; de outro texto, uma data inválida. */
export function fromIsoDay(day) {
  const [y, m, d] = String(day).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}
