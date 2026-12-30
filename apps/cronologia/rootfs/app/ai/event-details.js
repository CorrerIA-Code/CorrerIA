// O Local e observações desligado, nas ferramentas de criar e de editar um compromisso.
const OFF = "Local e observações está desligado no CronologIA (ligue com cronologia_mudar_opcoes, local_e_notas true).";
const written = (v) => String(v ?? "").trim() !== "";

/** A entrada de uma ferramenta com o notas só para os modelos (remédio, rotina, conta e manutenção), que têm as Observações sempre, como na tela. */
export function notesOfModels(tool) {
  const { notas } = tool.entrada.properties;
  if (!notas) return tool.entrada;
  const description = `Só de um remedio, rotina, conta ou manutencao: as observações.${tool.nome === "editar_compromisso" ? " Vazio tira." : ""}`;
  return { ...tool.entrada, properties: { ...tool.entrada.properties, notas: { ...notas, description } } };
}

/**
 * O pedido sem o que está desligado: um local ou umas notas escritos são recusados; vazios, saem, para não apagar o que o evento já tem.
 * on: {local, notas}; fields: na edição, os campos que ela muda (sem sobrar nenhum, é recusada); error: o erro da ferramenta.
 */
export function withoutDetailsOff(asked, kind, on, error, fields = null) {
  const a = { ...asked };
  for (const [field, isOn] of [["local", on.local], ["notas", on.notas || kind !== "compromisso"]]) {
    if (isOn || !(field in a)) continue;
    if (written(a[field])) throw error(OFF);
    delete a[field];
  }
  if (fields && !fields.some((c) => c in a)) throw error(OFF);
  return a;
}
