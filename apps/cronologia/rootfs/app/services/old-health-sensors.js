// Só a mudança: até a 1.278, o peso, a pressão, a temperatura e o sono eram achados pelo nome que o aplicativo do Home Assistant e o Google Health
// dão ao sensor. O que era achado assim fica escolhido na primeira abertura; daí em diante, quem escolhe é a pessoa (health-sensors.js).

// o fim do unique_id do sensor: o do Android (health_connect_…) e o do iPhone (health_…)
const MEASUREMENT = {
  health_connect_weight: "peso",
  health_body_mass: "peso",
  health_connect_systolic_blood_pressure: "maxima",
  health_blood_pressure_systolic: "maxima",
  health_connect_diastolic_blood_pressure: "minima",
  health_blood_pressure_diastolic: "minima",
  health_connect_body_temperature: "temperatura",
  health_body_temperature: "temperatura",
};
const SLEEP = {
  sleep_asleep: "dormiu",
  sleep_start_time: "inicio",
  sleep_end_time: "fim",
  sleep_deep: "profundo",
  sleep_light: "leve",
  sleep_rem: "rem",
  sleep_awake: "acordado",
  sleep_in_bed: "cama",
  resting_heart_rate: "batimentos",
  heart_rate_variability: "variacao",
  oxygen_saturation: "oxigenio",
  respiratory_rate: "respiracao",
};

/** As medidas de cada celular: Map aparelho → {campo: entity_id}. ents: config/entity_registry/list, o único que diz o unique_id. */
export function medidasDeAntes(ents) {
  const out = new Map();
  for (const e of Array.isArray(ents) ? ents : []) {
    if (!e || e.platform !== "mobile_app" || !e.device_id || e.disabled_by || !/^sensor\./.test(e.entity_id || "")) continue;
    const field = MEASUREMENT[(/_(health_[a-z_]+)$/.exec(e.unique_id || "") || [])[1]];
    if (field) out.set(e.device_id, { ...out.get(e.device_id), [field]: e.entity_id });
  }
  return out;
}

const primeiroNome = (t) =>
  String(t || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean);

/**
 * O sono de cada pessoa: {pessoa: {campo: entity_id}}. ditos: {pessoa: o id do aparelho, ou false: não mostrar}, a escolha da versão de antes; sem
 * ela, valia o aparelho com o primeiro nome da pessoa. ents: config/entity_registry/list_for_display.
 */
export function sonoDeAntes(ents, devs, peopleList, spokenList) {
  const names = new Map((Array.isArray(devs) ? devs : []).map((d) => [d.id, d.name_by_user || d.name || ""]));
  const devices = new Map();
  for (const e of (ents && Array.isArray(ents.entities) && ents.entities) || []) {
    const field = e.pl === "google_health" && e.di && /^sensor\./.test(e.ei || "") && SLEEP[e.tk];
    if (field) devices.set(e.di, { ...devices.get(e.di), [field]: e.ei });
  }
  const key = (n) => primeiroNome(n).join(" ");
  const spoken = new Map(Object.entries(spokenList || {}).map(([n, v]) => [key(n), v]));
  const freeList = [...devices.keys()].filter((id) => devices.get(id).fim && ![...spoken.values()].includes(id));
  const out = {};
  for (const person of peopleList) {
    const v = spoken.get(key(person));
    const withName = freeList.filter((id) => primeiroNome(names.get(id)).includes(primeiroNome(person)[0]));
    const s = v === false ? null : devices.get(v) || (withName.length === 1 ? devices.get(withName[0]) : null);
    if (s) out[person] = s;
  }
  return out;
}
