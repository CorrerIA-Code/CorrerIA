// Os campos que várias ferramentas do MemorIA pedem (tools.js): o bloco, a folha, os horários, as cores e de quem é.
import { PAPERS, PERIODS } from "../services/schedule.js";
import { COLORS } from "../data/store.js";

export const PERIOD_IDS = PERIODS.map((p) => p.id);

export const obj = (properties, required = []) => ({ type: "object", properties, required, additionalProperties: false });
export const DATE = { type: "string", description: "AAAA-MM-DD (ou hoje, ontem, amanhã)." };
export const BLOCK = { type: "string", description: "O id ou o nome do bloco (de memoria_resumo)." };
export const SHEET = {
  folha: { type: "string", description: "O id da folha (de memoria_resumo, memoria_buscar ou memoria_ler_bloco)." },
  bloco: { type: "string", description: "Sem o id da folha: o id ou o nome do bloco, com o numero." },
  numero: { type: "integer", description: "Com o bloco: o número da folha no bloco (1 é a primeira, -1 a última)." },
};
export const TIMES = { type: "array", items: { type: "string" }, description: "Horários HH:MM, como 07:00 e 22:30." };
export const ARCHIVED = { type: "boolean", description: "true: inclui os blocos arquivados." };
export const STAYS = { type: "integer", minimum: 0, maximum: 1440, description: "Fica no Agora: por quantos minutos o horário vale, de 5 em 5 (60: 1 hora). 0: até o próximo." };
export const OWNER_FIELD = { type: "string", description: "De quem é: o nome de uma pessoa da casa (só ela vê o bloco no Agora); vazio ou Todos: de todos." };
export const BLOCK_FIELDS = {
  categoria: { type: "string", description: "O id ou o nome da categoria." },
  de: OWNER_FIELD,
  cor: { type: "string", enum: COLORS },
  papel: { type: "string", enum: PAPERS },
  periodos: { type: "array", items: { type: "string", enum: PERIOD_IDS }, description: "Quando abre sozinho: manha, tarde e noite." },
  horarios: { ...TIMES, description: "Horários exatos em que abre sozinho (HH:MM)." },
  fica_no_agora: STAYS,
  so_eu_vejo: { type: "boolean", description: "true: só quem pede vê o bloco, na tela do MemorIA. Ele some daqui e das outras pessoas, e só essa pessoa desliga, pela tela. Use só quando ela pedir para esconder o bloco dos outros." },
  // Só com Usar cômodos e Usar equipamentos ligados em Integrações › InventarIA
  comodos: { type: "array", items: { type: "string" }, maxItems: 40, description: "Os cômodos do InventarIA (nome ou id); lista vazia tira. Só com Cômodos do InventarIA ligado." },
  equipamentos: { type: "array", items: { type: "string" }, maxItems: 10, description: "Os equipamentos do InventarIA (nome ou id); lista vazia tira. Só com Equipamentos do InventarIA ligado." },
};
export const INV_FILTER = {
  comodo: { type: "string", description: "Só os blocos desse cômodo do InventarIA (nome ou id)." },
  equipamento: { type: "string", description: "Só os blocos desse equipamento do InventarIA (nome ou id)." },
};
