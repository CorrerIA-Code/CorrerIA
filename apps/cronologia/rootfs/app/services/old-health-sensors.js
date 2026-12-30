// Só a mudança: até a 1.278, o peso, a pressão, a temperatura e o sono eram achados pelo nome que o aplicativo do Home Assistant e o Google Health
// dão ao sensor. O que era achado assim fica escolhido na primeira abertura; daí em diante, quem escolhe é a pessoa (health-sensors.js).

// o fim do unique_id do sensor: o do Android (health_connect_…) e o do iPhone (health_…)
const MEDIDA = {
  health_connect_weight: "peso",
  health_body_mass: "peso",
  health_connect_systolic_blood_pressure: "maxima",
  health_blood_pressure_systolic: "maxima",
  health_connect_diastolic_blood_pressure: "minima",
  health_blood_pressure_diastolic: "minima",
  health_connect_body_temperature: "temperatura",
  health_body_temperature: "temperatura",
};
const SONO = {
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
    const campo = MEDIDA[(/_(health_[a-z_]+)$/.exec(e.unique_id || "") || [])[1]];
    if (campo) out.set(e.device_id, { ...out.get(e.device_id), [campo]: e.entity_id });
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
export function sonoDeAntes(ents, devs, pessoas, ditos) {
  const nomes = new Map((Array.isArray(devs) ? devs : []).map((d) => [d.id, d.name_by_user || d.name || ""]));
  const aparelhos = new Map();
  for (const e of (ents && Array.isArray(ents.entities) && ents.entities) || []) {
    const campo = e.pl === "google_health" && e.di && /^sensor\./.test(e.ei || "") && SONO[e.tk];
    if (campo) aparelhos.set(e.di, { ...aparelhos.get(e.di), [campo]: e.ei });
  }
  const chave = (n) => primeiroNome(n).join(" ");
  const dito = new Map(Object.entries(ditos || {}).map(([n, v]) => [chave(n), v]));
  const livres = [...aparelhos.keys()].filter((id) => aparelhos.get(id).fim && ![...dito.values()].includes(id));
  const out = {};
  for (const pessoa of pessoas) {
    const v = dito.get(chave(pessoa));
    const comNome = livres.filter((id) => primeiroNome(nomes.get(id)).includes(primeiroNome(pessoa)[0]));
    const s = v === false ? null : aparelhos.get(v) || (comNome.length === 1 ? aparelhos.get(comNome[0]) : null);
    if (s) out[pessoa] = s;
  }
  return out;
}
