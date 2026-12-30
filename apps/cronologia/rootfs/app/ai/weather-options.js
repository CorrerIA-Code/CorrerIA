// O tempo pela IA: as opções (a chuva na véspera, a região do INMET e a cidade da Defesa Civil) e os avisos de perigo que valem.
import { REGIONS, noticeName, whenNotice } from "../integrations/inmet.js";
import { foldText } from "../services/kinds.js";
import { askedHour } from "./hour-options.js";
import { READ_EVERY, readEvery } from "../services/house-hours.js";

/** Para o resumo: {avisos_de_perigo: [{aviso, quando, texto, fonte}]}; sem nenhum, ou com os avisos desligados, {}. weather: o tempo do índice. */
export function dangerSummary(weather, now) {
  const notices = (weather && weather.avisos) || [];
  if (!notices.length) return {};
  return { avisos_de_perigo: notices.map((a) => ({ aviso: noticeName(a), quando: whenNotice(a, now), ...(a.texto ? { texto: a.texto } : {}), fonte: a.fonte === "defesa" ? a.quem : "INMET" })) };
}

/** Para o agora, antes de tudo: o que já vale em vermelho, o que ainda vai começar sem cor. */
export const dangerRows = (weather, now) =>
  ((weather && weather.avisos) || []).map((a) => {
    const when = whenNotice(a, now);
    return { o: -1, k: String(a.inicio), l: { texto: noticeName(a), detalhe: when.charAt(0).toLowerCase() + when.slice(1), ...(a.inicio <= now ? { tom: "atrasado" } : {}), tipo: "aviso" } };
  });

/** O que muda e as frases do que mudou: {change, said}. fail(texto): o erro que a IA lê. */
export async function weatherOptions(asked, { app, cities, fail }) {
  const change = {};
  const said = [];
  const wanted = (field) => (foldText(asked[field]) === "nao" ? "" : foldText(asked[field]));
  if (asked.chuva !== undefined) {
    if (typeof asked.chuva !== "boolean") throw fail("chuva: true ou false.");
    change.chuva_vespera = asked.chuva;
    said.push(asked.chuva ? "a chuva dos compromissos de amanhã avisa na véspera" : "a chuva não avisa na véspera");
  }
  if (asked.leitura_minutos !== undefined) {
    if (readEvery(asked.leitura_minutos) !== asked.leitura_minutos) throw fail(`leitura_minutos: de ${READ_EVERY.min} a ${READ_EVERY.max}.`);
    change.tempo_cada = asked.leitura_minutos;
    said.push(`os avisos de tempestade são lidos a cada ${asked.leitura_minutos} minutos`);
  }
  if (asked.chuva_hora !== undefined) {
    change.chuva_hora = askedHour(asked, "chuva_hora", fail);
    said.push(`o aviso da chuva sai às ${asked.chuva_hora}`);
  }
  if (asked.tempestade !== undefined) {
    const region = Object.values(REGIONS).flatMap((names) => names.slice(1)).find((name) => foldText(name) === wanted("tempestade")) || null;
    if (!region && wanted("tempestade")) throw fail("tempestade: a região do INMET com o nome inteiro, como em Mais › Configurações › Integrações › Tempo, ou nao.");
    change.inmet = region;
    if (app.defesa && region !== app.inmet) change.defesa = null; // a cidade é da região de antes
    said.push(region ? `os avisos do INMET são os de ${region}` : "os avisos do INMET não chegam");
  }
  if (asked.defesa_civil !== undefined) {
    const region = "inmet" in change ? change.inmet : app.inmet;
    if (wanted("defesa_civil") && !region) throw fail("defesa_civil: mande junto a região, em tempestade.");
    const town = wanted("defesa_civil") ? (await cities(region)).find(({ nome: name }) => foldText(name) === wanted("defesa_civil")) : null;
    if (!town && wanted("defesa_civil")) throw fail(`defesa_civil: não achei essa cidade na região ${region}.`);
    change.defesa = town || null;
    said.push(town ? `os alertas da Defesa Civil são os de ${town.nome}` : "os alertas da Defesa Civil não chegam");
  }
  return { change, said };
}
