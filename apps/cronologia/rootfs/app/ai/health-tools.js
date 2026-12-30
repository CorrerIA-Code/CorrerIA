// Pelo CorrerIA: as ferramentas das medidas e a escolha do sensor de cada medida e do sono (o mesmo que a tela, screens/settings/sensors-ui.js). A escolha
// diz só o nome do sensor, nunca o número de alguém.
import { GROUPS } from "../services/health-sensors.js";
import { foldText } from "../services/kinds.js";
import { WHICH_ONES as QUAIS_MED, KINDS as TIPOS_MED, ofPeriod, when as quandoMediu, text as textoMedida } from "../services/measure-rules.js";
import { error, json, row } from "./tool-values.js";

const FIELDS = Object.values(GROUPS).flatMap((g) => Object.entries(g).map(([k, [name]]) => [k, name]));

export const SENSOR_FIELD = {
  type: "object",
  description: "Qual sensor da casa diz uma medida ou o sono de uma pessoa. O erro de um sensor que não serve lista os que servem.",
  properties: {
    pessoa: { type: "string" },
    campo: { type: "string", enum: FIELDS.map(([k]) => k), description: FIELDS.map(([k, name]) => `${k}: ${name}`).join("; ") },
    sensor: { type: "string", description: "O id (sensor.…) ou o nome; «nenhum» tira." },
  },
  required: ["pessoa", "campo", "sensor"],
};

/** Põe a escolha nas opções a gravar (changes) e devolve o que mudou, para a resposta. */
export async function chooseSensor({ pessoa: member, campo: field, sensor }, changes, { home, app, person, fail }) {
  const group = Object.keys(GROUPS).find((g) => Object.hasOwn(GROUPS[g], String(field)));
  if (!group) throw fail("sensor_de_saude: campo desconhecido.");
  const who = person(member);
  const name = GROUPS[group][field][0];
  const wants = String(sensor || "").trim();
  const allItems = (group === "sono" ? app.sono_sensores : (app.medidas || {}).sensores) || {};
  const { [field]: _, ...its } = allItems[who] || {};
  let says = "nenhum sensor";
  if (foldText(wants) !== "nenhum") {
    const fit = (await home.medidas.sensoresPara(group)).opcoes[field];
    const s = fit.find((x) => x.id === wants.toLowerCase()) || fit.find((x) => foldText(x.nome) === foldText(wants));
    if (!s) throw fail(fit.length ? `sensor_de_saude: «${wants.slice(0, 120)}» não serve para ${name}. Servem: ${fit.slice(0, 20).map((x) => `${x.nome} (${x.id})`).join(", ")}.` : `Nenhum sensor da casa serve para ${name}.`);
    its[field] = s.id;
    says = s.nome;
  }
  const sensorList = { ...allItems, [who]: its };
  if (group === "sono") changes.sono_sensores = sensorList;
  else changes.medidas = { on: false, celular: false, ...(changes.medidas || app.medidas || {}), sensores: sensorList };
  return `${name} de ${who}: ${says}`;
}

/** As ferramentas medidas e anotar_medida; quem responde é o MeasureTools, no fim. */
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

export const MeasureTools = (Base) => class extends Base {
  _enabledMeasurements() {
    const m = this.home.medidas;
    if (!m.opcoes().on) throw error("Peso, pressão e febre está desligado no CronologIA (ligue com cronologia_mudar_opcoes, medidas true).");
    return m;
  }

  /** As medidas de cada um (services/measures.js). */
  async _medidas(a, ctx, now) {
    const m = this._enabledMeasurements();
    const days = a.dias === undefined ? 90 : a.dias;
    if (!Number.isInteger(days) || days < 1 || days > 3650) throw error("dias: de 1 a 3650.");
    if (a.tipo !== undefined && !TIPOS_MED[a.tipo]) throw error(`tipo: ${QUAIS_MED.join(", ")}.`);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const src = (name) => {
      const l = (a.tipo ? [a.tipo] : QUAIS_MED).flatMap((t) => ofPeriod(m.de(name), t, days, +now)).sort((x, y) => y.em.localeCompare(x.em));
      return { nome: name, medidas: l.slice(0, 60).map((x) => ({ id: x.id, tipo: x.t, medida: textoMedida(x), quando: quandoMediu(x.em, +now, true) })), ...(l.length > 60 ? { ha_mais: l.length - 60 } : {}) };
    };
    return json({ dias: days, pessoas: names.map(src) });
  }

  async _anotar_medida(a, ctx, now) {
    const m = this._enabledMeasurements();
    const name = this._fromHome(a.pessoa);
    try {
      if (a.apagar !== undefined) return `${name}: apagada a medida ${textoMedida(m.apaga(name, row(a.apagar, 20)))}.`;
      if (a.quando !== undefined && !/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}$/.test(row(a.quando))) throw new Error("quando: AAAA-MM-DD HH:MM.");
      const x = m.notesDown(name, { t: a.tipo, v: a.valor, w: a.minima, em: a.quando === undefined ? "" : row(a.quando).replace(" ", "T") }, +now);
      return `${name}: ${TIPOS_MED[x.t].nome.toLowerCase()} ${textoMedida(x)}, ${quandoMediu(x.em, +now, true)}.`;
    } catch (err) {
      throw error(err.message);
    }
  }
};
