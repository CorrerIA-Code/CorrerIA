// Quando ninguém tem nada na agenda. As contas, que a tela e o servidor (a ferramenta horario_livre e a Conversa) usam. Só entra o que está na
// agenda: quem não anota parece sempre livre.

const MIN = 60000;
const PASSO = 30; // de meia em meia hora
const [DE, ATE] = [8 * 60, 22 * 60]; // o dia de quem combina alguma coisa
export const DURACOES = [30, 60, 120, 180];
export const DUR_MAX = { minutos: 720, horas: 12 };
export const MAX_DIAS = 62;

/** As partes do dia, em minutos; bom: o horário que se tenta primeiro. */
export const PARTES = [
  { id: "", label: "Tanto faz", icon: "clock", de: DE, ate: ATE },
  { id: "manha", label: "Manhã", icon: "sunrise", de: DE, ate: 12 * 60, bom: 9 * 60 },
  { id: "tarde", label: "Tarde", icon: "sun", de: 12 * 60, ate: 18 * 60, bom: 14 * 60 },
  { id: "noite", label: "Noite", icon: "moon", de: 18 * 60, ate: ATE, bom: 19 * 60 },
];
const parteDe = (id) => PARTES.find((p) => p.id === id) || PARTES[0];

const noDia = (dia, min) => new Date(dia.getFullYear(), dia.getMonth(), dia.getDate(), 0, min);
const amanha = (dia) => new Date(dia.getFullYear(), dia.getMonth(), dia.getDate() + 1);
const meiaNoite = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());

/**
 * O que está livre em cada dia de [de, ate): [{dia, janelas: [[minuto, minuto]], junto: [títulos]}].
 * eventos: [{inicio, fim, diaTodo, titulo}] (Date). O de dia todo de um dia só (um aniversário) não ocupa, e vai em junto; o de dois
 * dias ou mais (uma viagem) ocupa os dias dele. fora(dia): ninguém em casa. agora: o que já passou não conta.
 */
export function livres({ eventos, de, ate, parte = "", agora = null, fora = () => false }) {
  const p = parteDe(parte);
  const out = [];
  for (let dia = meiaNoite(de); dia < ate; dia = amanha(dia)) {
    const seguinte = amanha(dia);
    const doDia = eventos.filter((e) => e.inicio < seguinte && e.fim > dia);
    const comprido = (e) => e.diaTodo && e.fim - e.inicio > 25 * 60 * MIN;
    const junto = doDia.filter((e) => e.diaTodo && !comprido(e)).map((e) => e.titulo);
    let janelas = [];
    if (!fora(dia) && !doDia.some(comprido)) {
      // o minuto do dia em que cada um começa e acaba, dentro da parte do dia
      const min = (d) => Math.round((d - dia) / MIN);
      const cheio = doDia.filter((e) => !e.diaTodo).map((e) => [min(e.inicio), min(e.fim)]);
      if (agora && agora > dia) cheio.push([0, min(agora)]);
      cheio.sort((a, b) => a[0] - b[0]);
      let k = p.de;
      for (const [a, b] of cheio) {
        if (a > k) janelas.push([k, Math.min(a, p.ate)]);
        k = Math.max(k, b);
      }
      if (k < p.ate) janelas.push([k, p.ate]);
      janelas = janelas.filter(([a, b]) => b > a);
    }
    out.push({ dia, janelas, junto });
  }
  return out;
}

/**
 * Os horários em que cabe: o melhor de cada dia, do mais perto para o mais longe, e depois o segundo de cada dia (duas horas longe
 * do primeiro): [{inicio, fim, junto}]. Sem a parte do dia, tenta a noite de segunda a sexta e a manhã no fim de semana.
 */
export function horarios({ minutos, parte = "", ...o }) {
  const bom = (dia) => parteDe(parte).bom || (dia.getDay() % 6 ? 19 * 60 : 10 * 60);
  const [primeiros, segundos] = [[], []];
  for (const { dia, janelas, junto } of livres({ parte, ...o })) {
    const cabem = janelas.flatMap(([a, b]) => {
      const l = [];
      for (let m = Math.ceil(a / PASSO) * PASSO; m + minutos <= b; m += PASSO) l.push(m);
      return l;
    });
    const perto = (l) => l.reduce((x, m) => (x == null || Math.abs(m - bom(dia)) < Math.abs(x - bom(dia)) ? m : x), null);
    const poe = (lista, m) => m != null && lista.push({ inicio: noDia(dia, m), fim: noDia(dia, m + minutos), junto });
    const um = perto(cabem);
    poe(primeiros, um);
    poe(segundos, perto(cabem.filter((m) => Math.abs(m - um) >= Math.max(minutos, 120))));
  }
  return [...primeiros, ...segundos];
}

const hm = (min) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
/** «08:00–10:00, 12:30–22:00», para a IA; "" quando não sobra meia hora. */
export const janelasTexto = (l) => l.filter(([a, b]) => b - a >= PASSO).map(([a, b]) => `${hm(a)}–${hm(b)}`).join(", ");
