// Os prazos que cada casa escolhe: no Ajustes do bloco, com quantos dias sem escrever ele conta como parado e até quantos dias daqui uma validade conta no
// cardápio; na Gravar conversa, depois de quantas horas ela para sozinha. O servidor, a tela e as ferramentas usam estes.
const whole = (n, [min, max]) => Number.isInteger(n) && n >= min && n <= max;

export const IDLE_DAYS = 30; // de início
export const IDLE_RANGE = [2, 3650];
export const idleOk = (n) => whole(n, IDLE_RANGE);
export const idleOf = (block) => (block && idleOk(block.parado) ? block.parado : IDLE_DAYS);

export const DUE_DAYS = 14;
export const DUE_RANGE = [1, 365];
export const dueOk = (n) => whole(n, DUE_RANGE);
export const dueOf = (block) => (block && dueOk(block.vence) ? block.vence : DUE_DAYS);

export const RECORD_HOURS = 2;
export const HOURS_RANGE = [1, 24];
export const hoursOk = (n) => whole(n, HOURS_RANGE);
export const HOUR_MB = 115; // uma hora de som de 16 kHz, 16 bits, mono
