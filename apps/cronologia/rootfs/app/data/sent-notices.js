// O que já foi avisado no celular: cada aviso sai uma vez, também depois de o app reiniciar, e o que não chegou em nenhum celular sai de novo.
const TRY_FOR = 30 * 60000; // o aviso que nenhum celular recebeu: por quanto tempo tentar de novo
const TRY_EVERY = 60000; // e de quanto em quanto tempo

export const SentNotices = (Base) => class extends Base {
  /** Phone alerts already sent for an occurrence (so a restart does not send them again). */
  markSent(key, stage, targets) {
    const s = this.data.sent[key] || (this.data.sent[key] = { targets: [] });
    s[stage] = new Date().toISOString();
    s.targets = [...new Set([...(s.targets || []), ...targets])];
    this.save();
  }

  /**
   * Depois de mandar: em quantos celulares chegou. Se em nenhum (o Home Assistant reiniciando), o aviso fica para tentar de novo, a cada minuto e
   * por meia hora desde a primeira vez. Devolve se ainda vai tentar.
   */
  received(key, howMany, stage = "on", now = Date.now()) {
    const s = this.data.sent[key];
    if (!s) return false;
    const failed = (s.falhou ||= {});
    if (howMany) delete failed[stage];
    else failed[stage] ||= new Date(now).toISOString();
    if (!Object.keys(failed).length) delete s.falhou;
    this.save();
    return !howMany && now - Date.parse(failed[stage]) < TRY_FOR;
  }

  /** Este aviso já saiu? O que não chegou em nenhum celular espera a vez de tentar de novo (received). */
  wasSent(key, stage = "on", now = Date.now()) {
    const s = this.data.sent[key];
    if (!s || !s[stage]) return false;
    const failed = s.falhou && s.falhou[stage];
    return !(failed && now - Date.parse(failed) < TRY_FOR && now - Date.parse(s[stage]) >= TRY_EVERY);
  }
};
