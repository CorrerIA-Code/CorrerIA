// Pelo CorrerIA: as ferramentas das medidas e a escolha do sensor de cada medida e do sono (o mesmo que a tela, screens/settings/sensors-ui.js). A escolha
// diz só o nome do sensor, nunca o número de alguém.
import { GRUPOS } from "../services/health-sensors.js";
import { foldText } from "../services/kinds.js";
import { QUAIS as QUAIS_MED } from "../services/measure-rules.js";

const CAMPOS = Object.values(GRUPOS).flatMap((g) => Object.entries(g).map(([k, [nome]]) => [k, nome]));

export const SENSOR_FIELD = {
  type: "object",
  description: "Qual sensor da casa diz uma medida ou o sono de uma pessoa. O erro de um sensor que não serve lista os que servem.",
  properties: {
    pessoa: { type: "string" },
    campo: { type: "string", enum: CAMPOS.map(([k]) => k), description: CAMPOS.map(([k, nome]) => `${k}: ${nome}`).join("; ") },
    sensor: { type: "string", description: "O id (sensor.…) ou o nome; «nenhum» tira." },
  },
  required: ["pessoa", "campo", "sensor"],
};

/** Põe a escolha nas opções a gravar (changes) e devolve o que mudou, para a resposta. */
export async function chooseSensor({ pessoa, campo, sensor }, changes, { home, app, person, fail }) {
  const grupo = Object.keys(GRUPOS).find((g) => Object.hasOwn(GRUPOS[g], String(campo)));
  if (!grupo) throw fail("sensor_de_saude: campo desconhecido.");
  const quem = person(pessoa);
  const nome = GRUPOS[grupo][campo][0];
  const quer = String(sensor || "").trim();
  const todos = (grupo === "sono" ? app.sono_sensores : (app.medidas || {}).sensores) || {};
  const { [campo]: _, ...dela } = todos[quem] || {};
  let diz = "nenhum sensor";
  if (foldText(quer) !== "nenhum") {
    const servem = (await home.medidas.sensoresPara(grupo)).opcoes[campo];
    const s = servem.find((x) => x.id === quer.toLowerCase()) || servem.find((x) => foldText(x.nome) === foldText(quer));
    if (!s) throw fail(servem.length ? `sensor_de_saude: «${quer.slice(0, 120)}» não serve para ${nome}. Servem: ${servem.slice(0, 20).map((x) => `${x.nome} (${x.id})`).join(", ")}.` : `Nenhum sensor da casa serve para ${nome}.`);
    dela[campo] = s.id;
    diz = s.nome;
  }
  const sensores = { ...todos, [quem]: dela };
  if (grupo === "sono") changes.sono_sensores = sensores;
  else changes.medidas = { on: false, celular: false, ...(changes.medidas || app.medidas || {}), sensores };
  return `${nome} de ${quem}: ${diz}`;
}

/** As ferramentas medidas e anotar_medida; quem responde é o tools.js. */
export const measureTools = (obj) => [
  {
    nome: "medidas",
    titulo: "Peso, pressão e temperatura",
    grava: false,
    descricao:
      "As medidas anotadas no CronologIA para cada pessoa e pet: peso, pressão e temperatura, da mais nova para a mais antiga. Diga só os números e as datas: não diga se estão bons ou ruins nem dê conselho de saúde; quem avalia é o médico.",
    entrada: obj({
      pessoa: { type: "string", description: "O nome da pessoa ou do pet. Sem ele, todos." },
      tipo: { type: "string", enum: QUAIS_MED, description: "Só um tipo de medida." },
      dias: { type: "integer", description: "Quantos dias para trás (1 a 3650). Sem ele, 90." },
    }),
  },
  {
    nome: "anotar_medida",
    titulo: "Anotar uma medida",
    grava: true,
    descricao: "Anota o peso (kg), a pressão (máxima e mínima, em mmHg; «12 por 8» é 120 e 80) ou a temperatura (°C) de uma pessoa ou de um pet. Com apagar, tira a medida desse id (cronologia_medidas).",
    entrada: obj(
      {
        pessoa: { type: "string", description: "O nome da pessoa ou do pet." },
        tipo: { type: "string", enum: QUAIS_MED },
        valor: { type: "number", description: "O peso, a temperatura ou, na pressão, a máxima." },
        minima: { type: "number", description: "Só na pressão: a mínima." },
        quando: { type: "string", description: "AAAA-MM-DD HH:MM. Sem ele, agora." },
        apagar: { type: "string", description: "O id da medida a apagar." },
      },
      ["pessoa"],
    ),
  },
];
