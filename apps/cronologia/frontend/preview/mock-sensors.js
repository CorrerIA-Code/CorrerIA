// Os sensores de saúde da prévia: o relógio de cada pessoa, com a noite de hoje inventada, o celular do Davi e a balança.
export function houseSensors() {
  const today = (h, m) => new Date().setHours(h, m, 0, 0);
  const [states, entities, devs] = [[], [], []];
  const device = (id, name, sensorList) => {
    devs.push({ id, name });
    for (const [end, itemName, state, attributes] of sensorList) {
      entities.push({ ei: `sensor.${id}_${end}`, di: id, en: itemName });
      states.push({ entity_id: `sensor.${id}_${end}`, state: String(state), attributes: { friendly_name: `${name} ${itemName}`, ...attributes } });
    }
  };
  const lasts = (end, name, min) => [end, name, min, { device_class: "duration", unit_of_measurement: "min" }];
  const nightTime = (wokeUp, bed) => {
    const end = Math.max(today(0, 1), Math.min(wokeUp, Date.now() - 60000));
    return [["dormiu_as", "Sono início", new Date(end - bed * 60000).toISOString(), { device_class: "timestamp" }], ["acordou_as", "Sono fim", new Date(end).toISOString(), { device_class: "timestamp" }]];
  };
  device("pulseira_davi", "Pulseira Davi", [...nightTime(today(6, 45), 455), lasts("sono", "Sono", 440), lasts("sono_profundo", "Sono profundo", 70), lasts("sono_leve", "Sono leve", 260), lasts("sono_rem", "Sono REM", 110), lasts("acordado", "Acordado", 15),
    ["repouso", "Batimentos em repouso", 58, { unit_of_measurement: "bpm" }], ["oxigenio", "Oxigênio no sangue", 96, { unit_of_measurement: "%" }]]);
  device("relogio_aurora", "Relógio da Aurora", [...nightTime(today(7, 10), 505), lasts("acordada", "Acordada", 25)]);
  const day = { date: new Date(today(7, 0) - 86400000).toISOString() };
  device("celular_davi", "Celular do Davi", [["peso", "Peso", 82.4, { unit_of_measurement: "kg", device_class: "weight", ...day }], ["pressao_maxima", "Pressão máxima", 121, { unit_of_measurement: "mmHg", device_class: "pressure", ...day }],
    ["pressao_minima", "Pressão mínima", 79, { unit_of_measurement: "mmHg", device_class: "pressure", ...day }], ["temperatura", "Temperatura do corpo", 36.6, { unit_of_measurement: "°C", device_class: "temperature", ...day }]]);
  device("balanca", "Balança do banheiro", [["peso", "Peso", 58.2, { unit_of_measurement: "kg", device_class: "weight" }]]);
  return { states, ents: { entities }, devs };
}

const device = (name, where, ...does) => ({
  nome: name,
  onde: where,
  opcoes: does.map((f, i) => ({ id: `${{ terminou: "sensor", abriu: "binary_sensor", desligou: "switch" }[f]}.${name.toLowerCase().replace(/[^a-z]+/g, "_")}_${i}`, faz: f, nome: "", ...(name === "Lava-louças" || name === "Secadora" || name === "Forno" ? { palavras: true } : {}) })),
});
/** Os aparelhos da prévia que marcam a rotina e os que dizem o estado com palavras de fora da tabela. */
export const DEVICES = [device("Lava-louças", "Cozinha", "terminou"), device("Robô aspirador", "Sala", "terminou"), device("Tomada da lavadora", "Lavanderia", "terminou", "desligou"), device("Luz da varanda", "Varanda", "desligou"), device("Porta da lavanderia", "Lavanderia", "abriu"), device("Torneira do jardim", "Jardim", "desligou")];
export const OTHER_DEVICES = [device("Forno", "Cozinha", "terminou"), device("Secadora", "Lavanderia", "terminou")];
export const DEVICE_STATES = ["Roupa seca", "Resfriando", "Secando", "Aquecendo"].map((state) => ({ estado: state, quer_dizer: "" }));
