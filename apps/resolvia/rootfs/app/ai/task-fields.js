// O que as ferramentas do ResolvIA deixam pôr numa tarefa, conforme o que está ligado no app.
import { TIME_MAX } from "../services/per-task.js";

const DATA = { type: "string", description: "AAAA-MM-DD, hoje ou amanhã." };
export const WEEK = ["domingo", "segunda", "terca", "quarta", "quinta", "sexta", "sabado"];

/** What can be set on a task, by what is on in the app (on: {due, notes, repeat, points, rooms, equips, ext}). */
export function taskProps(on, edit) {
  const p = {
    texto: { type: "string", description: edit ? "O nome novo." : "O nome da tarefa, curto, como a pessoa escreveria. Várias de uma vez: uma por linha." },
  };
  if (on.due) {
    p.prazo = edit ? { type: "string", description: "AAAA-MM-DD, hoje ou amanhã; vazio tira o prazo." } : DATA;
    p.horario = { type: "string", description: edit ? "HH:MM; vazio deixa o dia todo." : "HH:MM (sem horário: o dia todo)." };
  }
  if (on.notes) p.notas = { type: "string", description: edit ? "Detalhes; vazio apaga." : "Detalhes, links." };
  // Os passos de uma tarefa (ficam no ResolvIA; o Home Assistant e a Alexa mostram só a tarefa)
  p.passos = { type: "array", items: { type: "string" }, description: edit ? "Os passos da tarefa, na ordem, no lugar dos de antes (o que continua igual fica como estava, feito ou por fazer); [] tira todos." : "Os passos da tarefa, na ordem, para riscar um por um." };
  if (on.tempo) p.minutos = { type: "integer", minimum: edit ? 0 : 1, maximum: TIME_MAX, description: `Quanto tempo a tarefa leva, em minutos${edit ? "; 0 tira" : ""}.` };
  if (on.dividir) p.de_quem = { type: "string", description: `De quem é a tarefa: o nome da pessoa da casa${edit ? "; vazio tira" : ""}.` };
  if (on.folha) p.como_se_faz = { type: "string", description: `A folha do MemorIA que explica a tarefa passo a passo: o título ou o id dela${edit ? "; vazio tira" : ""}.` };
  // Os lugares do mapa do Home Assistant: quem chega recebe a tarefa no celular
  p.chegar_em = { type: "array", items: { type: "string" }, description: `Lembrar no celular de quem chegar a estes lugares do mapa do Home Assistant (["Mercado"], ["Casa"]).${edit ? " [] tira todos." : ""}` };
  if (on.repeat) {
    p.repetir_dias = { type: "integer", minimum: edit ? 0 : 1, maximum: 365, description: `Volta sozinha N dias depois de concluída (1 todo dia, 7 toda semana, 30 todo mês)${edit ? "; 0 para de repetir" : ""}.` };
    // The fixed ones, on the calendar
    p.repetir_semana = { type: "array", items: { type: "string", enum: WEEK }, description: `Repetição fixa: depois de concluída, volta no próximo dia marcado da semana (["segunda"]: toda segunda, como o lixo reciclável). No lugar de repetir_dias${edit ? "; [] para de repetir" : ""}.` };
    p.repetir_dia_mes = { type: "integer", minimum: edit ? 0 : 1, maximum: 31, description: `Repetição fixa: depois de concluída, volta todo mês nesse dia (5: todo dia 5, como uma conta; 31: o último dia do mês). No lugar de repetir_dias${edit ? "; 0 para de repetir" : ""}.` };
    p.repetir_ano = { type: "string", description: `Repetição fixa: volta todo ano nesse dia, DD/MM (10/01: todo 10 de janeiro, como o IPTU). No lugar de repetir_dias${edit ? '; "" para de repetir' : ""}.` };
    p.repetir_meses = { type: "integer", minimum: edit ? 0 : 2, maximum: 120, description: `Repetição fixa: volta de N em N meses, no dia do prazo da tarefa (sem prazo, no dia de hoje); 6 com o prazo em 10/01 volta em 10/07. No lugar de repetir_dias${edit ? "; 0 para de repetir" : ""}.` };
    p.repetir_dias_uteis = { type: "boolean", description: `Somente dias úteis: a volta que cai num fim de semana ou feriado nacional vai para o dia útil seguinte (com repetir_dias 1: todo dia útil). Junto de uma repetição${edit ? " ou sozinho, na repetição que a tarefa já tem; false desliga" : ""}.` };
  }
  if (on.points) p.pontos = { type: "integer", minimum: 0, maximum: 1000, description: `Pontos no placar do CronologIA para quem concluir${edit ? "; 0 tira" : ""}.` };
  if (on.rooms) p.comodos = { type: "array", items: { type: "string" }, description: `Os cômodos (nome ou id, do InventarIA)${edit ? "; [] tira" : ""}.` };
  if (on.equips) p.equipamentos = { type: "array", items: { type: "string" }, description: `Os equipamentos ou móveis (nome, do InventarIA); o cômodo vem deles${edit ? "; [] tira" : ""}.` };
  if (on.ext) p.externo = { type: "string", description: `Serviço externo: quem faz, de fora da casa (ex.: Eletricista); "sim" sem dizer quem${edit ? '; vazio tira' : ""}.` };
  return p;
}
