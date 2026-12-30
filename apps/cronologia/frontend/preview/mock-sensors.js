// Os sensores de saúde da prévia: o relógio de cada pessoa, com a noite de hoje inventada, o celular do Davi e a balança.
export function houseSensors() {
  const hoje = (h, m) => new Date().setHours(h, m, 0, 0);
  const [states, entities, devs] = [[], [], []];
  const aparelho = (id, name, sensores) => {
    devs.push({ id, name });
    for (const [fim, nome, state, attributes] of sensores) {
      entities.push({ ei: `sensor.${id}_${fim}`, di: id, en: nome });
      states.push({ entity_id: `sensor.${id}_${fim}`, state: String(state), attributes: { friendly_name: `${name} ${nome}`, ...attributes } });
    }
  };
  const dura = (fim, nome, min) => [fim, nome, min, { device_class: "duration", unit_of_measurement: "min" }];
  const noite = (acordou, cama) => {
    const fim = Math.max(hoje(0, 1), Math.min(acordou, Date.now() - 60000));
    return [["dormiu_as", "Sono início", new Date(fim - cama * 60000).toISOString(), { device_class: "timestamp" }], ["acordou_as", "Sono fim", new Date(fim).toISOString(), { device_class: "timestamp" }]];
  };
  aparelho("pulseira_davi", "Pulseira Davi", [...noite(hoje(6, 45), 455), dura("sono", "Sono", 440), dura("sono_profundo", "Sono profundo", 70), dura("sono_leve", "Sono leve", 260), dura("sono_rem", "Sono REM", 110), dura("acordado", "Acordado", 15),
    ["repouso", "Batimentos em repouso", 58, { unit_of_measurement: "bpm" }], ["oxigenio", "Oxigênio no sangue", 96, { unit_of_measurement: "%" }]]);
  aparelho("relogio_aurora", "Relógio da Aurora", [...noite(hoje(7, 10), 505), dura("acordada", "Acordada", 25)]);
  const dia = { date: new Date(hoje(7, 0) - 86400000).toISOString() };
  aparelho("celular_davi", "Celular do Davi", [["peso", "Peso", 82.4, { unit_of_measurement: "kg", device_class: "weight", ...dia }], ["pressao_maxima", "Pressão máxima", 121, { unit_of_measurement: "mmHg", device_class: "pressure", ...dia }],
    ["pressao_minima", "Pressão mínima", 79, { unit_of_measurement: "mmHg", device_class: "pressure", ...dia }], ["temperatura", "Temperatura do corpo", 36.6, { unit_of_measurement: "°C", device_class: "temperature", ...dia }]]);
  aparelho("balanca", "Balança do banheiro", [["peso", "Peso", 58.2, { unit_of_measurement: "kg", device_class: "weight" }]]);
  return { states, ents: { entities }, devs };
}

const device = (nome, onde, ...faz) => ({
  nome,
  onde,
  opcoes: faz.map((f, i) => ({ id: `${{ terminou: "sensor", abriu: "binary_sensor", desligou: "switch" }[f]}.${nome.toLowerCase().replace(/[^a-z]+/g, "_")}_${i}`, faz: f, nome: "", ...(nome === "Lava-louças" || nome === "Secadora" || nome === "Forno" ? { palavras: true } : {}) })),
});
/** Os aparelhos da prévia que marcam a rotina e os que dizem o estado com palavras de fora da tabela. */
export const DEVICES = [device("Lava-louças", "Cozinha", "terminou"), device("Robô aspirador", "Sala", "terminou"), device("Tomada da lavadora", "Lavanderia", "terminou", "desligou"), device("Luz da varanda", "Varanda", "desligou"), device("Porta da lavanderia", "Lavanderia", "abriu"), device("Torneira do jardim", "Jardim", "desligou")];
export const OTHER_DEVICES = [device("Forno", "Cozinha", "terminou"), device("Secadora", "Lavanderia", "terminou")];
export const DEVICE_STATES = ["Roupa seca", "Resfriando", "Secando", "Aquecendo"].map((estado) => ({ estado, quer_dizer: "" }));
