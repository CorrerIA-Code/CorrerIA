// O que os pedaços da casa (home.js) usam em comum: as contas de dia e hora, o que um calendário deixa fazer e o erro com código.
import crypto from "node:crypto";

export const DAY = 86400000;
export const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };
export const pad = (n) => String(n).padStart(2, "0");
export const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export const msOf = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(s) ? new Date(...s.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0))).getTime() : Date.parse(s));
export const hm = (ms) => {
  const d = new Date(ms);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
};
export const hashOf = (key) => crypto.createHash("sha1").update(key).digest("hex").slice(0, 10);
export const coded = (code, message) => Object.assign(new Error(message), { code });
