// As ferramentas dos serviços de fora: os jogos do time (integrations/football.js) e a cota dos voos (integrations/flights.js), em texto.
const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const pad = (n) => String(n).padStart(2, "0");

export const FOOTBALL_TOOL = {
  nome: "jogos_do_time",
  titulo: "Jogos do time",
  grava: false,
  descricao: "Os próximos jogos do time de futebol da casa e os últimos placares, com o campeonato, o adversário, o dia e a hora. O placar chega com alguns minutos de atraso. Os jogos aparecem na agenda só para ver.",
  entrada: { type: "object", properties: { quantos: { type: "integer", minimum: 1, maximum: 20, description: "Quantos dos próximos (padrão 5)." } }, required: [], additionalProperties: false },
};

/** «sábado, 09/01/2027, às 16:00: Time Azul x Time Verde (Brasileirão)»; com o placar, «Time Azul 2 x 1 Time Verde». */
export function matchText(m) {
  const d = new Date(m.quando);
  const day = `${WEEK[d.getDay()]}, ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
  const when = m.situacao === "adiado" ? "adiado" : m.hora ? `${day}, às ${pad(d.getHours())}:${pad(d.getMinutes())}` : `${day}, sem horário`;
  const names = m.placar ? `${m.casa} ${m.placar[0]} x ${m.placar[1]} ${m.fora}` : `${m.casa} x ${m.fora}`;
  return `${when}: ${names}${m.campeonato ? ` (${m.campeonato})` : ""}${m.situacao === "agora" ? ", jogando agora" : ""}`;
}

export function footballText(index, { quantos: howMany = 5 } = {}) {
  if (!index || !index.on) throw new Error("Os jogos do time estão desligados: ligue em Mais › Configurações › Integrações › Futebol.");
  const list = (title, matches) => (matches.length ? [`${title}:`, ...matches.map((m) => `- ${matchText(m)}`)] : []);
  const live = index.jogos.filter((m) => m.situacao === "agora");
  const next = index.jogos.filter((m) => m.situacao === "vai" || m.situacao === "adiado").slice(0, howMany);
  const last = index.jogos.filter((m) => m.situacao === "acabou").slice(-3).reverse();
  const lines = [...list("Agora", live), ...list(`Próximos jogos do ${index.time}`, next), ...list("Últimos placares", last)];
  return lines.join("\n") || `Nenhum jogo do ${index.time} nos próximos 90 dias.`;
}

export const QUOTAS_TOOL = {
  nome: "cotas",
  titulo: "Limites das integrações",
  grava: false,
  descricao: "Quanto da cota gratuita das APIs configuradas no CronologIA já foi usado (AirLabs).",
  entrada: { type: "object", properties: {}, required: [], additionalProperties: false },
};

export function quotasText(flights, now) {
  if (!flights || !flights.chave()) return JSON.stringify({ app: "CronologIA", apis: [] });
  const { usadas: used = null, limite: limit = null, restam: remain = null } = flights.cota(now) || {};
  return JSON.stringify({ app: "CronologIA", apis: [{ nome: "AirLabs", periodo: "mes", usadas: used, limite: limit, restam: remain, real: false }] });
}
