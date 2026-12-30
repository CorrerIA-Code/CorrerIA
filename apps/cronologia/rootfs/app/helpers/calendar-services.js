// Os nomes de fora que a agenda reconhece, da tabela que fica no GitHub (tables/calendar-services.json): as integrações de calendário do Home Assistant e os serviços de
// chamada de vídeo.
import bundled from "../tables/calendar-services.json" with { type: "json" };

const isText = (x, max) => typeof x === "string" && x.trim() === x && x.length > 1 && x.length <= max;
export function checkServices(data) {
  const { calendarios: calendars, videochamadas: calls } = data || {};
  if (!Array.isArray(calendars) || !calendars.length || calendars.length > 200) throw new Error("os nomes dos calendários");
  for (const row of calendars) if (!Array.isArray(row) || row.length !== 3 || !/^[a-z0-9_]{2,60}$/.test(row[0]) || !isText(row[1], 60) || !/^[a-z0-9-]{2,40}$/.test(row[2])) throw new Error(`os nomes dos calendários: ${row}`);
  if (!Array.isArray(calls) || !calls.length || calls.length > 200 || !calls.every((x) => isText(x, 60) && x === x.toLowerCase())) throw new Error("os serviços de chamada de vídeo");
}

let calendars = {};
let internet = /https?:\/\//i;
export function useServices(data) {
  calendars = Object.fromEntries(data.calendarios.map(([id, name, icon]) => [id, { name, icon }]));
  internet = new RegExp(`https?:\\/\\/|\\b(${data.videochamadas.map((x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})\\b`, "i");
}
useServices(bundled.data);

/** O nome do grupo de cada integração de calendário (Mais › Calendários). */
export function platform(id) {
  if (calendars[id]) return calendars[id].name;
  const s = String(id || "").replace(/_/g, " ");
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : "Outros";
}
export const platformIcon = (id) => (calendars[id] || {}).icon || "calendar";
/** Uma reunião pela internet: a chuva não muda nada. */
export const viaInternet = (local) => internet.test(local || "");
