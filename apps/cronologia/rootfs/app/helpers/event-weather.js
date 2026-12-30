// O tempo na hora de um compromisso, pela previsão do Home Assistant. Puro: o servidor (a véspera, a ferramenta da agenda) e a tela (a linha e a
// ficha) fazem a mesma conta. A previsão é a de casa: {horas: [[instante, graus, chance, mm, como]], dias: [[AAAA-MM-DD, máxima, mínima, chance, mm,
// como]]}; o que o serviço de tempo não diz vem null.
const HOUR = 3600000;
const CHANCE = 50; // por cento: daí para cima, chove
const MM = 0.2; // sem a chance, a chuva da hora
const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const dayOnly = (s) => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s);
const rains = (chance, mm, how) => (chance != null ? chance >= CHANCE : mm != null ? mm >= MM : /rain|pouring|hail/.test(how || ""));

/** Uma reunião pela internet: a chuva não muda nada. */
export const viaInternet = (local) => /https?:\/\/|\b(meet\.google|google meet|zoom\.us|zoom|teams\.microsoft|microsoft teams|skype|online|on-line|videochamada)\b/i.test(local || "");

/**
 * {hora, chove, chance, como, graus} (a hora em que a chuva começa) ou, sem a previsão da hora, {dia: true, chove, chance, como, max,
 * min}; null: sem previsão, ou já passou. start e end: Date, ou o AAAA-MM-DD do dia todo.
 */
export function eventTime(prev, { start, end }, now = Date.now()) {
  if (!prev) return null;
  const day = dayOnly(start);
  const [src, until] = day ? [new Date(`${start}T00:00:00`), new Date(`${end}T00:00:00`)] : [new Date(start), new Date(end)];
  if (!(until > now) && !(+until === +src && src > now)) return null;
  if (!day && until - src <= 12 * HOUR) {
    // o que falta dele: do começo (ou de agora) ao fim, pelas horas cheias
    const t0 = Math.floor(Math.max(+src, now) / HOUR) * HOUR;
    const hourList = (prev.horas || []).filter(([t]) => t >= t0 && (t < +until || t === t0));
    if (hourList.length && hourList[0][0] < t0 + HOUR) {
      const getsWet = hourList.find(([, , chance, mm, how]) => rains(chance, mm, how));
      const [t, , chance, , how] = getsWet || hourList[0];
      return { hora: Math.max(t, Math.floor(+src / HOUR) * HOUR), chove: !!getsWet, chance, como: how, graus: hourList[0][1] };
    }
  }
  const d = (prev.dias || []).find(([x]) => x === ymd(new Date(Math.max(+src, now))));
  return d ? { dia: true, chove: rains(d[3], d[4], d[5]), chance: d[3], como: d[5], max: d[1], min: d[2] } : null;
}

/** «Chuva às 16h · 24°», «24°»; sem a previsão da hora, a do dia: «Chuva no dia · 18° a 27°». */
export function timeText(t) {
  if (!t) return "";
  const g = (n) => (n == null ? "" : `${Math.round(n)}°`);
  const degrees = t.dia ? [g(t.min), g(t.max)].filter(Boolean).join(" a ") : g(t.graus);
  return [t.chove ? (t.dia ? "Chuva no dia" : `Chuva às ${new Date(t.hora).getHours()}h`) : "", degrees].filter(Boolean).join(" · ");
}
