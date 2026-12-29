// As opções do tempo pela IA: a chuva na véspera, a região do INMET e a cidade da Defesa Civil.
import { REGIOES } from "../integrations/inmet.js";
import { foldText } from "../services/kinds.js";

/** O que muda e as frases do que mudou: {change, said}. fail(texto): o erro que a IA lê. */
export async function weatherOptions(asked, { app, cities, fail }) {
  const change = {};
  const said = [];
  const wanted = (field) => (foldText(asked[field]) === "nao" ? "" : foldText(asked[field]));
  if (asked.chuva !== undefined) {
    if (typeof asked.chuva !== "boolean") throw fail("chuva: true ou false.");
    change.chuva_vespera = asked.chuva;
    said.push(asked.chuva ? "a chuva dos compromissos de amanhã avisa às 18h" : "a chuva não avisa na véspera");
  }
  if (asked.tempestade !== undefined) {
    const region = Object.values(REGIOES).flatMap((names) => names.slice(1)).find((name) => foldText(name) === wanted("tempestade")) || null;
    if (!region && wanted("tempestade")) throw fail("tempestade: a região do INMET com o nome inteiro, como em Mais › Configurações › Integrações › Tempo, ou nao.");
    change.inmet = region;
    if (app.defesa && region !== app.inmet) change.defesa = null; // a cidade é da região de antes
    said.push(region ? `os avisos do INMET são os de ${region}` : "os avisos do INMET não chegam");
  }
  if (asked.defesa_civil !== undefined) {
    const region = "inmet" in change ? change.inmet : app.inmet;
    if (wanted("defesa_civil") && !region) throw fail("defesa_civil: mande junto a região, em tempestade.");
    const town = wanted("defesa_civil") ? (await cities(region)).find(({ nome }) => foldText(nome) === wanted("defesa_civil")) : null;
    if (!town && wanted("defesa_civil")) throw fail(`defesa_civil: não achei essa cidade na região ${region}.`);
    change.defesa = town || null;
    said.push(town ? `os alertas da Defesa Civil são os de ${town.nome}` : "os alertas da Defesa Civil não chegam");
  }
  return { change, said };
}
