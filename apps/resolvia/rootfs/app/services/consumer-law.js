// O prazo da lei para reclamar de um serviço (Código de Defesa do Consumidor, art. 26), da tabela consumer-law. O servidor põe a que vale (services/context.js), e a
// tela, a que recebeu dele (api/app-hass.js): os dois fazem a mesma conta.
let law = { reclamar_duravel: 0 };

/** Confere a tabela inteira ({desistir, reclamar_duravel, reclamar_nao_duravel}, em dias); lança um erro no primeiro problema. */
export function checkConsumerLaw(data) {
  for (const field of ["desistir", "reclamar_duravel", "reclamar_nao_duravel"]) {
    const days = data && data[field];
    if (!Number.isInteger(days) || days < 1 || days > 3650) throw new Error(`o prazo ${field}`);
  }
}

export const useConsumerLaw = (data) => {
  law = data;
};

/** Quantos dias a lei dá para reclamar de um serviço durável, contados de quando ele terminou. */
export const warrantyDays = () => law.reclamar_duravel;
