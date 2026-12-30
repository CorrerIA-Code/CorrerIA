/* As regras que mudam por decisão de fora e a tela usa nas contas: as tabelas do servidor (data/tables.py). Sem elas (a prévia), as que vieram com o módulo. */
import commonBanks from "../../app/tables/banks.json";
import healthPlan from "../../app/tables/health-plan.json";
import mailServers from "../../app/tables/mail-servers.json";
import savingsRule from "../../app/tables/savings-rule.json";
import suggestedNames from "../../app/tables/suggested-names.json";

const BUNDLED = { health_plan: healthPlan.data, suggested_names: suggestedNames.data, savings_rule: savingsRule.data, common_banks: commonBanks.data, mail_servers: mailServers.data };
let rules = BUNDLED;
export const useOutsideRules = state => { rules = Object.fromEntries(Object.entries(BUNDLED).map(([name, data]) => [name, (state && state[name]) || data])); };
/* Em quantos dias o plano de saúde paga um reembolso */
export const planRefundDays = () => rules.health_plan.reembolso;
/* Os programas de milhas (milhas) e os níveis de conta e de cartão (niveis) que a tela sugere */
export const suggested = kind => rules.suggested_names[kind];
/* Os bancos mais comuns (bancos) e os nomes que o Novo banco sugere (sugestoes); quem usa é o known-banks.js */
export const banksTable = () => rules.common_banks;
/* Os provedores de e-mail; quem usa é o mail-providers.js */
export const mailTable = () => rules.mail_servers;
/* A regra da poupança que vale no dia (AAAA-MM-DD) */
export const savingsRuleOn = day => rules.savings_rule.regras.findLast(r => r.desde <= day) || rules.savings_rule.regras[0];
