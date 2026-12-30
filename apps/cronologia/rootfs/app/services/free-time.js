// Quando ninguém tem nada na agenda. As contas, que a tela e o servidor (a ferramenta horario_livre e a Conversa) usam. Só entra o que está na
// agenda: quem não anota parece sempre livre.

const MIN = 60000;
const STEP = 30; // de meia em meia hora
const [SRC, UNTIL] = [8 * 60, 22 * 60]; // o dia de quem combina alguma coisa
export const DURATIONS = [30, 60, 120, 180];
export const DUR_MAX = { minutos: 720, horas: 12 };
export const MAX_DAYS = 62;

/** As partes do dia, em minutos; bom: o horário que se tenta primeiro. */
export const PARTS = [
  { id: "", label: "Tanto faz", icon: "clock", de: SRC, ate: UNTIL },
  { id: "manha", label: "Manhã", icon: "sunrise", de: SRC, ate: 12 * 60, bom: 9 * 60 },
  { id: "tarde", label: "Tarde", icon: "sun", de: 12 * 60, ate: 18 * 60, bom: 14 * 60 },
  { id: "noite", label: "Noite", icon: "moon", de: 18 * 60, ate: UNTIL, bom: 19 * 60 },
];
const partOf = (id) => PARTS.find((p) => p.id === id) || PARTS[0];

const onDay = (day, min) => new Date(day.getFullYear(), day.getMonth(), day.getDate(), 0, min);
const tomorrow = (day) => new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());

/**
 * O que está livre em cada dia de [de, ate): [{dia, janelas: [[minuto, minuto]], junto: [títulos]}].
 * eventos: [{inicio, fim, diaTodo, titulo}] (Date). O de dia todo de um dia só (um aniversário) não ocupa, e vai em junto; o de dois
 * dias ou mais (uma viagem) ocupa os dias dele. fora(dia): ninguém em casa. agora: o que já passou não conta.
 */
export function freeList({ eventos: events, de: src, ate: until, parte: part = "", agora: now = null, fora: outside = () => false }) {
  const p = partOf(part);
  const out = [];
  for (let day = midnight(src); day < until; day = tomorrow(day)) {
    const following = tomorrow(day);
    const ofDay = events.filter((e) => e.inicio < following && e.fim > day);
    const long = (e) => e.diaTodo && e.fim - e.inicio > 25 * 60 * MIN;
    const together = ofDay.filter((e) => e.diaTodo && !long(e)).map((e) => e.titulo);
    let dialogs = [];
    if (!outside(day) && !ofDay.some(long)) {
      // o minuto do dia em que cada um começa e acaba, dentro da parte do dia
      const min = (d) => Math.round((d - day) / MIN);
      const full = ofDay.filter((e) => !e.diaTodo).map((e) => [min(e.inicio), min(e.fim)]);
      if (now && now > day) full.push([0, min(now)]);
      full.sort((a, b) => a[0] - b[0]);
      let k = p.de;
      for (const [a, b] of full) {
        if (a > k) dialogs.push([k, Math.min(a, p.ate)]);
        k = Math.max(k, b);
      }
      if (k < p.ate) dialogs.push([k, p.ate]);
      dialogs = dialogs.filter(([a, b]) => b > a);
    }
    out.push({ dia: day, janelas: dialogs, junto: together });
  }
  return out;
}

/**
 * Os horários em que cabe: o melhor de cada dia, do mais perto para o mais longe, e depois o segundo de cada dia (duas horas longe
 * do primeiro): [{inicio, fim, junto}]. Sem a parte do dia, tenta a noite de segunda a sexta e a manhã no fim de semana.
 */
export function schedules({ minutos: minutesCount, parte: part = "", ...o }) {
  const bom = (day) => partOf(part).bom || (day.getDay() % 6 ? 19 * 60 : 10 * 60);
  const [firstItems, seconds] = [[], []];
  for (const { dia: day, janelas: dialogs, junto: together } of freeList({ parte: part, ...o })) {
    const theyFit = dialogs.flatMap(([a, b]) => {
      const l = [];
      for (let m = Math.ceil(a / STEP) * STEP; m + minutesCount <= b; m += STEP) l.push(m);
      return l;
    });
    const near = (l) => l.reduce((x, m) => (x == null || Math.abs(m - bom(day)) < Math.abs(x - bom(day)) ? m : x), null);
    const put = (itemList, m) => m != null && itemList.push({ inicio: onDay(day, m), fim: onDay(day, m + minutesCount), junto: together });
    const one = near(theyFit);
    put(firstItems, one);
    put(seconds, near(theyFit.filter((m) => Math.abs(m - one) >= Math.max(minutesCount, 120))));
  }
  return [...firstItems, ...seconds];
}

const hm = (min) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
/** «08:00–10:00, 12:30–22:00», para a IA; "" quando não sobra meia hora. */
export const dialogsText = (l) => l.filter(([a, b]) => b - a >= STEP).map(([a, b]) => `${hm(a)}–${hm(b)}`).join(", ");
