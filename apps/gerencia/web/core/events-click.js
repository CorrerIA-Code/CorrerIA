/* O clique em cada botão da tela. */
import { generateSample } from "../api/demo-data.js";
import { MISSING, failedMsg, requestAgain } from "../api/server.js";
import { noSkipUsage } from "../components/ai-usage.js";
import { openCamera, camPhoto, camGallery, camLight, camReady, closeCamera } from "../components/camera.js";
import { dcAction, ic } from "../components/date-field.js";
import { goFetch } from "../components/nav.js";
import { sendPhoto, chooseFile, noAccent, viewPhoto } from "../components/photos.js";
import { SEARCHES, DEFAULT_DISABLED, applySearches, iaOn, moreSection, hasSearch } from "../components/search.js";
import { TOP_SHEET, openSheet, confirm, closeSheet, storeSheet, renderSheet, leaveQuestion } from "../components/sheet.js";
import { closedList } from "../components/tabs-and-folds.js";
import { AIS, loadIA, loadVoice, startSpeech, finishSpeaking, readyVoice } from "../components/voice.js";
import { DEFAULT_CATEGORIES, findEntry, addYm, recurringContributions, compToday, accountOf, cashDate, isRec, entriesBetween, materialize, newContribution, nextYm, recurringReceipts, hasDiscounts, hasParts, ymToday } from "../helpers/cash-math.js";
import { clone, fData, today, iso, moneyNum, pData, parseNum, plural, store, uid } from "../helpers/format.js";
import { bankOf, idxOf, kindOf, todayValue } from "../helpers/investments-math.js";
import { openWasThere, openBankStatement, openIA, grabBankStatement, aiRead, aiPickFile, aiUsePhotos } from "../screens/ai-reader.js";
import { canAICard, reviseInvestItem, saveAI } from "../screens/ai-review.js";
import { OPEN_ITEMS, FB, openBank, brBankByName, saveBank } from "../screens/bank-form.js";
import { checkFind, batchArrived, startBatch, batchSources, removeFound } from "../screens/benefit-cards.js";
import { ADDED, FBEN, openBenefit, openViewBenefits, benAccount, afterTheOther, explainBenefit, sourceForm, saveBenefit, dropMiles, useBenefit } from "../screens/benefit-form.js";
import { BLER, openReadBenefits, benOf, blerPhotos, blerRead, blerPickFile, saveAndReadBenefits } from "../screens/benefits-reader.js";
import { GOAL_CARDS, goalCards, isMiles, milesName } from "../screens/benefits.js";
import { bankNoticeAction } from "../screens/bank-notices.js";
import { FREM, openEmail, openRecurringIA, openEmailMenu, openSender, applyEmails, loadEmails, chooseNoticeSensor, emailAction, addingEmail, chosenServer, mailAction, openFinanceAction, draftOF, saveSender, useRecurringAI } from "../screens/bill-emails.js";
import { LIMIT_WARNS, limitWarns, CAT_YEAR, CAT_PER, openMonthCat, catLimit, setCATYEAR, ymOk } from "../screens/cash-categories.js";
import { SAFE_BOX, FCOF, openSafe, openYearAccounts, openSafeMove, openPeriod, openPix, openWantSafe, fixUp, findSafe, applyPeriod, yearBills, generatePix, saveVaultMove, saveWantsVault } from "../screens/cash-flow.js";
import { LT, toggleTop, lselEdit, lselDelete, lselStart, lselEnd, lselSave, cashMonth } from "../screens/cash.js";
import { openChartOrder, showChart, restoreOrder } from "../screens/charts.js";
import { olderMessages, CH, openPath, openChat, attachmentOf, readyChat, startDictation, confirmChatAction, editFoldAll, editChatAction, sendChat, storeAsked, stopDictation, newQuestion, chatQuestions, defaultQuestions, finishDictation } from "../screens/chat.js";
import { energyAction } from "../screens/energy.js";
import { changeFund, fundosAcao, pickFund, quotaToast } from "../screens/fund-quotas.js";
import { LF, BENEFIT_MODES, REFUND_NEW, openAssetChoice, openNewChoice, openEntry, refundFormAction, enableIncomeTax, enableSplit, lockedElectricity, peopleSplitting, repeatsRecurring, round2, setLF, lastAccount } from "../screens/entry-form-parts.js";
import { deleteEntry, readWithCamera, saveEntry } from "../screens/entry-form.js";
import { FMETA, openGoal, goalSource, saveGoal } from "../screens/goals.js";
import { openFreebie, resolveFree } from "../screens/home.js";
import { loadAssets, buildAssets } from "../screens/house-goods.js";
import { addDiscount, readReceipt, switchDiscountMode } from "../screens/income-deductions.js";
import { AP, F, TR, openInvest, openIndex, openInvestment, openTransfer, confirmInvest, confirmTransfer, saveInvestment, setF } from "../screens/investment-form.js";
import { openHorizon, applyHorizon } from "../screens/investments-charts.js";
import { openReserve } from "../screens/investments.js";
import { OP_ALL, loadOpportunities, setOPALL } from "../screens/opportunities.js";
import { AJ, FC, PF, PG, openSetting, openCategory, openPay, newCategory, confirmSetting, confirmStatement, confirmPay, payStatement, setFC } from "../screens/pay.js";
import { loadPromos } from "../screens/promotions.js";
import { openCashPrice, openFinForm, finAction } from "../screens/purchase-simulator.js";
import { openNewPassword, quotesAction, saveNewPassword } from "../screens/quotes-and-passwords.js";
import { lateAction } from "../screens/overdue.js";
import { numberAction } from "../components/number-choice.js";
import { refundAction } from "../screens/refunds.js";
import { REL, REL_GR, REL_OB, downloadReportPdf, relAgain } from "../screens/report.js";
import { HF, HV, openHours, openViewHours, deleteHours, daysWithoutTime, isHourLocked, buildDaysWithoutHours, buildViewHours, didNoWork, saveHours, followSchedule, removeSlacks } from "../screens/salary-hours.js";
import { openYearlyTip, loadTips, confirmYearlyTip, joinAnd } from "../screens/saving-tips.js";
import { openBackups, openVersions, whatGoesOut, refreshTables } from "../screens/settings-data.js";
import { beforeTxt, loadNoticePeople, copyText, tipsFreq } from "../screens/settings.js";
import { editAccess } from "../shared/access.js";
import { copyField } from "../shared/copy-field.js";
import { asText, html, markBusy, travar } from "../shared/lit.js";
import { foldSide } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { $, BANK_COLORS, assetRate } from "./constants.js";
import { TARGET_RANGE, saveAssetRate } from "./events-input.js";
import { MORE_ANCHOR, goTo, render } from "./render.js";
import { api, persist } from "./save.js";
import { S, SALARY, normalize, saveUI } from "./state.js";
import { applyTheme } from "./theme.js";

/* ------------------------------------------------------------------ eventos */
document.addEventListener('click', ev => {
  const el = ev.target.closest('[data-a]');
  if (!el) return;
  const a = el.dataset.a, v = el.dataset.v, id = el.dataset.id;
  switch (a) {
    case 'tab': { // a barra de baixo (Mais abre o menu) ou um atalho para um quadro de Mais
      const al = v === 'mais' && MORE_ANCHOR[el.dataset.ancora];
      if (al && al[1]) S.ui.maisAba = al[1];
      goTo(v, el.dataset.ancora, al ? al[0] : '');
      break;
    }
    case 'mais-tela': goTo('mais', null, v); break;
    case 'lado-dobrar': foldSide(); break;
    case 'mais-volta': goTo('mais'); break;
    case 'dc': case 'dc-cal': case 'dc-mes': case 'dc-meses': case 'dc-ir': dcAction(a, id, v || ''); break;
    case 'novo':
      // Em Mais › Bancos, um banco; em Mais › Benefícios, um benefício: em Categorias, uma
      if (S.ui.tab === 'mais' && S.ui.maisTela === 'bancos') openBank(null);
      else if (moreSection() === 'financia') openFinForm();
      else if (moreSection() === 'reembolsos') openEntry(null, Object.assign({ tipo: 'despesa' }, REFUND_NEW));
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'categorias') openCategory(null, 'despesa');
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'beneficios') openAssetChoice();  // Benefício ou oportunidade
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'caixa') openEntry(null, { tipo: 'despesa', repete: 'mensal' });
      // O banco escolhido nos Filtros também vem junto
      else if (S.ui.tab === 'investimentos') openInvestment(null, Object.assign({}, S.ui.filtro === 'terc' && S.ui.pessoa ? { titular: 'terceiros', terceiro: S.ui.pessoa } : {},
        S.ui.banco && S.ui.banco !== '-' && bankOf(S.ui.banco) ? { banco: S.ui.banco } : {}));
      else if (S.ui.tab === 'caixa') openEntry(null, { tipo: S.ui.cxFiltro === 'entradas' ? 'receita' : 'despesa' });
      else openNewChoice();
      break;
    case 'novo-inv': openInvestment(null); break;
    case 'lanc-novo': openEntry(null, { tipo: v === 'receita' ? 'receita' : 'despesa' }); break;
    // A Nova despesa já em Todo mês
    case 'fixo-novo': openEntry(null, { tipo: 'despesa', repete: 'mensal' }); break;
    case 'lanc': openEntry(id); break;
    case 'lsel-comecar': lselStart(); break;
    case 'lsel-fim': lselEnd(); break;
    case 'lsel-marcar': if (S.lsel) { if (S.lsel.has(id)) S.lsel.delete(id); else S.lsel.add(id); render(); } break;
    case 'lsel-todos': { const P = S.lselPodem || [], allItems = P.length && P.every(x => S.lsel.has(x)); S.lsel = new Set(allItems ? [] : P); render(); break; }
    case 'lsel-alterar': lselEdit(); break;
    case 'lsel-apagar': lselDelete(); break;
    case 'lt-set': if (LT) { LT[el.dataset.k] = v; renderSheet(); } break;
    case 'lt-ok': lselSave(); break;
    case 'lanc-pagar': {
      const l = findEntry(id);
      if (l && isRec(l) && (hasParts(l) || hasDiscounts(l))) { openEntry(id); Object.assign(LF, { pago: true, pagoMexido: true, descAberto: true, confirmando: true }); renderSheet(); }
      else openPay(id);
      break;
    }
    case 'pg-ok': confirmPay(); break;
    case 'inv-aplicar': openInvest(v); break;
    case 'inv-transferir': openTransfer(v); break;
    case 'tr-para': TR.para = v; if (TR.erro === 'para') TR.erro = ''; renderSheet(); break;
    case 'tr-tudo': { const src = S.d.investimentos.find(i => i.id === TR.de); if (src) { TR.valor = round2(todayValue(src)); TR.erro = ''; } renderSheet(); break; }
    case 'tr-apagar': TR.apagar = !!v; renderSheet(); break;
    case 'tr-ok': confirmTransfer(); break;
    case 'ap-destino': AP.destino = v; renderSheet(); break;
    case 'ap-modo': if (AP.modo !== v) { Object.assign(AP, { modo: v, valor: 0, total: 0, erro: '' }); renderSheet(); requestAnimationFrame(() => { const x = $('#apply-v'); if (x) x.focus(); }); } break;
    case 'ap-conta': AP.conta = v; renderSheet(); break;
    case 'ap-ok': confirmInvest(); break;
    case 'pg-inv': PG.inv = v; PG.erroInv = ''; renderSheet(); break;
    case 'lf-inv': LF.investimento = v; LF.erroInv = ''; delete LF.erros.investimento; renderSheet(); break;
    case 'fatura-abrir': S.ui.faturaAberta = S.ui.faturaAberta === v ? null : v; render(); break;
    case 'fatura-pagar': payStatement(v); break;
    case 'pf-ok': confirmStatement(); break;
    case 'pf-compras': PF.compras = !PF.compras; renderSheet(); break;
    case 'cx-ajuste': openSetting(); break;
    case 'number-set': case 'number-other': numberAction(a, el.dataset.k, v); break;
    case 'late-more': S.ui.cxAtrasadas = true; render(); break;
    case 'late-open': case 'late-mark': case 'late-all': case 'late-keep': case 'late-paid': case 'late-delete': lateAction(a, v); break;
    case 'aj-ok': confirmSetting(); break;
    case 'aj-sinal': if (AJ) { AJ.neg = v === '-'; renderSheet(); } break;
    case 'cx-modo': S.ui.cxModo = v; S.ui.cxSel = null; saveUI(); render(); break;
    case 'cx-mes': S.ui.cxMes = +v === 0 ? null : addYm(cashMonth(), +v); S.ui.faturaAberta = null; S.ui.cxSel = null; render(); break;
    case 'comp-modo': {
      // No salário, sem escolha, o primeiro recebimento fixo
      const fx = v === 'salario' && !recurringReceipts().some(r => r.id === S.d.ajustes.mes_fixo) ? (recurringReceipts()[0] || {}).id || '' : null;
      persist(d => { d.ajustes.mes_fecha = v; if (fx !== null) d.ajustes.mes_fixo = fx; },
        { ultimo: 'O mês fecha no último dia', dia: 'O mês fecha num dia fixo', salario: 'O mês fecha no salário' }[v]).then(ok => { if (ok) { S.ui.cxMes = null; S.previsaoRev = null; render(); } });
      break;
    }
    case 'cx-filtro': S.ui.cxFiltro = v; saveUI(); render(); break;
    case 'cx-agrupar': store.set('agrupar', { ...store.get('agrupar', {}), caixa: v }); render(); break;
    case 'inv-agrupar': store.set('agrupar', { ...store.get('agrupar', {}), invest: v }); render(); break;
    case 'inv-grupo': { const f = new Set(store.get('inv-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('inv-grupos', [...f]); render(); break; }
    case 'uso-por': { const g = store.get('agrupar', {}); g.uso = v; store.set('agrupar', g); noSkipUsage(render); break; }
    case 'agrupar-dobra': { toggleTop('agrupar-fechado', v); if (v === 'uso') { noSkipUsage(render); break; } render(); break; }
    case 'nov-antes': S.novAntes = !S.novAntes; render(); break;  // As Versões anteriores do Novidades da versão
    case 'filtros-dobra': toggleTop('filtros-fechado', v); render(); break;
    case 'cx-grupo': { const f = new Set(store.get('cx-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('cx-grupos', [...f]); render(); break; }
    case 'cx-periodo': if (v === 'outro') openPeriod(); else { S.ui.cxPeriodo = v; saveUI(); render(); } break;
    case 'cat-per': if (v === 'outro') openMonthCat(); else if (CAT_PER.some(([k]) => k === v)) { S.ui.catPer = v; S.ui.cxSel = null; saveUI(); render(); } break;
    case 'cat-ano': setCATYEAR(CAT_YEAR + (+v)); renderSheet(); break;
    case 'cat-mes': if (ymOk(v)) { Object.assign(S.ui, { catPer: 'outro', catMes: v, cxSel: null }); saveUI(); closeSheet(); render(); } break;
    case 'cx-per-pre': applyPeriod(...v.split(',')); break;
    case 'cx-per-ok': applyPeriod($('#per-behind').value, $('#per-front').value); break;
    case 'g-anos-outro': openHorizon(); break;
    case 'g-anos-pre': applyHorizon(v); break;
    case 'g-anos-ok': applyHorizon($('#horizon-years').value); break;
    case 'mais-aba': S.ui.maisAba = v; if (v === 'dados') S.backups = null; saveUI(); render(); { const t = $('.more-tab-row'); if (t && t.getBoundingClientRect().top < 0) t.scrollIntoView({ block: 'start' }); } break;
    case 'uso-dia': S.usoSel = v; render(); break;
    case 'bk-restaurar':
      confirm({ titulo: 'Restaurar backup?', texto: html`Os dados de agora são trocados pelos do backup <b>${v}</b>. Antes, o GerencIA guarda uma cópia do que existe hoje em Versões anteriores.`, botao: 'Restaurar',
        acao: () => api.restoreBackup(v).then(d => { S.d = normalize(d); if (TOP_SHEET) closeSheet(); render(); toast('Backup restaurado'); }).catch(e => toast(failedMsg('Não consegui restaurar.', e))) });
      break;
    // Os Gastos e os Recebimentos por categoria juntos na tela; a parte tocada guarda de qual dos dois é (data-t)
    case 'cx-sel': { const k = `${el.dataset.t || 'despesa'}:${v}`; S.ui.cxSel = S.ui.cxSel === k ? null : k; render(); break; }
    case 'cx-ir': S.ui.cxModo = 'lista'; S.ui.cxMes = null; S.ui.cxFiltro = v || 'tudo'; goTo('caixa'); break;
    case 'inv-modo': S.invFoco = v; if (S.ui.tab !== 'investimentos') goTo('investimentos'); else render(); break;
    case 'escolha': { const o = TOP_SHEET && TOP_SHEET.opcoes && TOP_SHEET.opcoes[+v]; closeSheet(); if (o) o.acao(); break; }
    case 'fixo': { const r = S.d.recorrencias.find(x => x.id === id); if (r) openEntry(`v:${r.id}:${nextYm(r)}`); break; }
    case 'dica-anual': openYearlyTip(v); break;
    case 'aporte-ajustar': { const fx = recurringContributions(); if (fx.length === 1) openEntry(`v:${fx[0].id}:${nextYm(fx[0])}`); else goTo('mais', 'fixos', 'caixa'); break; }
    case 'aporte-novo': newContribution(); break;
    case 'reserva-ajustar': openReserve(); break;
    case 'reserva-meta': S.resOutro = false; persist(d => { d.ajustes.reserva_meta = +v; }); break;
    case 'reserva-outro': S.resOutro = true; renderSheet(); break;
    case 'ano-ajustar': openYearAccounts(); break;
    case 'ano-guardar': {
      const c = yearBills();
      if (c && c.inv) openEntry(null, { tipo: 'despesa', aporte: true, categoria: 'c-investimentos', repete: 'mensal', cartao: false, descricao: 'Contas do ano', valor: c.faltaMes, investimento: c.inv.id, anoInv: c.inv.id });
      break;
    }
    case 'ano-inv': persist(d => { d.ajustes.ano_inv = v; }); break;
    case 'ano-conta': { const k = el.dataset.k; persist(d => { const l = d.ajustes.ano_conta || []; d.ajustes.ano_conta = l.includes(k) ? l.filter(x => x !== k) : l.concat(k); }); break; }
    case 'dica-fora': persist(d => { d.ajustes.dicas_fora = [...new Set([...(d.ajustes.dicas_fora || []), v])]; }, 'Dica dispensada'); break;
    // As Categorias com o seu período; o mês da dica no Outro (ou o Mês atual e o Mês passado, quando é um deles)
    case 'dica-cat': S.ui.cxModo = 'categorias'; Object.assign(S.ui, v === compToday() ? { catPer: 'mes' } : v === addYm(compToday(), -1) ? { catPer: 'passado' } : { catPer: 'outro', catMes: v }); saveUI(); goTo('caixa'); break;
    // O aviso do limite: a categoria escolhida no Categorias deste mês (o cartão aberto, se estava fechado)
    case 'cat-limite': {
      Object.assign(S.ui, { cxModo: 'categorias', catPer: 'mes', cxSel: `despesa:${v}` });
      closedList().delete('cx-por-categoria');
      goTo('caixa');
      const e = $('#app .composition.on');
      if (e) e.scrollIntoView({ block: 'center' });
      break;
    }
    case 'dicas-conferir': if (S.dicas) S.dicas.conferindo = true; render(); loadTips(true); break;
    case 'op-conferir': if (S.oport) S.oport.conferindo = true; render(); loadOpportunities(true); break;
    case 'op-todas': setOPALL(!OP_ALL); render(); break;
    case 'op-grupo': { const f = new Set(store.get('op-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('op-grupos', [...f]); render(); break; }
    case 'op-alvo-limpar': { const k = el.dataset.k; if (TARGET_RANGE[k] && S.d.ajustes[k] != null) persist(d => { d.ajustes[k] = null; }, 'Alvo tirado'); break; }
    case 'promo-conferir': if (S.promos) S.promos.conferindo = true; render(); loadPromos(true); break;
    case 'op-testar': api.oportTest().then(r => toast(r.passam ? 'Aviso enviado para o seu celular.' : 'Aviso enviado para o seu celular (nada no alvo agora).'), e => toast(e.message)); break;
    case 'dicas-voltar': persist(d => { d.ajustes.dicas_fora = []; }, 'Dicas de volta'); break;
    case 'dicas-freq': persist(d => { d.ajustes.dicas_freq = tipsFreq(v); }); break;
    case 'en-cada': persist(d => { d.ajustes.en_cada = Number(v) || 0; }); break;
    case 'ben-dias': persist(d => { d.ajustes.ben_dias = Number(v) || 30; }, `A cada ${v} dias`); break;
    case 'conta-dias': persist(d => { d.ajustes.conta_aviso_dias = +v; }, beforeTxt(+v)); break;
    case 'aviso-hora': { const k = el.dataset.k; if (v !== S.d.ajustes[k]) persist(d => { d.ajustes[k] = v; }, 'Horário salvo'); break; }
    case 'acesso-todos': if (S.acesso.todos !== !!v) editAccess({ todos: !!v }, v ? 'Todos da casa abrem o GerencIA' : 'Só quem você escolher abre o GerencIA'); break;
    case 'acesso-quem': { const u = S.acesso.logins.find(x => x.id === v);
      if (u && !u.admin) editAccess({ quem: S.acesso.logins.filter(x => (x.id === v ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o GerencIA` : `${u.nome} abre o GerencIA`); break; }
    case 'aviso-pessoa': { const k = ['email_para', 'op_para', 'en_para', 'ben_para', 'hora_aviso_para', 'conta_aviso_para', 'inv_aviso_para'].includes(el.dataset.k) ? el.dataset.k : 'dicas_para'; persist(d => { const p = new Set(d.ajustes[k] || []); if (p.has(v)) p.delete(v); else p.add(v); d.ajustes[k] = [...p]; }); break; }
    case 'emails-all': S.ui.emailsAll = true; render(); break;
    case 'pending-all': S.ui.pendingAll = true; render(); break;
    case 'email-abrir': openEmail(v); break;
    case 'email-ignorar': { const s = AIS || {}; closeSheet(); if (s.email) emailAction('ignorar', s.email, s.celular ? 'Compras ignoradas' : 'Fatura ignorada', s.vistas); break; }
    case 'compra-cel': { const sensor = el.dataset.k; chooseNoticeSensor(sensor, !(sensor in (S.d.ajustes.compras_sensores || {}))); break; }
    case 'bank-notices': case 'bank-notice-yes': case 'bank-notice-no': case 'bank-notices-dismiss': case 'bank-notice-forget': bankNoticeAction(a, id); break;
    case 'email-ler': emailAction('ler', v, 'Lendo com IA'); break;
    case 'mail-nova': S.mailNova = true; render(); break;
    case 'mail-salvar': { const r = k => String(($('#mail-' + k) || {}).value || '').trim();
      mailAction({ email: r('email'), senha: r('senha'), servidor: chosenServer(r('email')) }, 'Conta de e-mail ligada', 'Testando a senha…'); break; }
    case 'mail-tirar': { const c = ((S.emails && S.emails.caixas) || []).find(x => x.id === v); if (!c) break;
      confirm({ titulo: 'Tirar esta conta?', texto: 'As faturas de ' + c.nome + ' param de chegar. As que já chegaram continuam.', botao: 'Tirar', perigo: true, acao: () => mailAction({ tirar: v }, 'Conta tirada') }); break; }
    case 'email-procurar': travar(el); api.emailSearch().then(applyEmails, e => { el.disabled = false; toast(e.message); }); break;
    case 'email-de-add': addingEmail(); break;
    case 'email-de-rm': persist(d => { d.ajustes.email_de = (d.ajustes.email_de || []).filter(x => x !== v); }); break;
    case 'email-remetente': openSender(v); break;
    case 'email-menu': openEmailMenu(v); break;
    case 'recolher': if (OPEN_ITEMS.has(v)) OPEN_ITEMS.delete(v); else OPEN_ITEMS.add(v); if (el.closest('#sheets')) renderSheet(); else render(); break;
    case 'email-regra-rm': persist(d => { d.ajustes.email_remetentes = (d.ajustes.email_remetentes || []).filter(r => r.de !== v); }, 'Regra tirada').then(ok => { if (ok) loadEmails(true); }); break;
    case 'frem-de': if (FREM) { FREM.de = v; renderSheet(); } break;
    case 'frem-acao': if (FREM) { FREM.acao = v; FREM.erro = ''; renderSheet(); } break;
    case 'frem-salvar': if (FREM) saveSender(); break;
    case 'aviso-testar': travar(el); api.testNotice(v).then(() => toast('Aviso enviado para o seu celular.'), e => toast(e.message)).finally(() => { el.disabled = false; }); break;
    case 'da-ok': confirmYearlyTip(); break;
    case 'categoria': openCategory(id); break;
    case 'categoria-nova': openCategory(null, v); break;
    case 'cat-tipo': FC.tipo = v; renderSheet(); break;
    case 'cat-cor': FC.cor = v; renderSheet(); break;
    case 'cat-avisa': Object.assign(FC, v ? { avisa: v, avisaOutro: false } : { avisaOutro: true }, { erroAvisa: '' }); renderSheet(); break;
    case 'cat-ind': FC.indicador = v; renderSheet(); break;  // O No CorrerIA
    case 'graf-ordem': openChartOrder(); break;  // Gráficos › Ordem dos cartões
    case 'agora-ordem': openChartOrder('agora'); break;  // Agora › Ordem dos cartões
    case 'graf-mostrar': showChart(v, el.dataset.q); break;
    case 'rel-ordem': openChartOrder('relatorio'); break;  // A da aba aberta do Relatório
    case 'graf-ordem-voltar': restoreOrder(el.dataset.q); break;
    case 'cat-salvar': {
      const name = FC.id === SALARY ? 'Salário' : (FC.nome || '').trim(), other = !FC.id && !!el.dataset.mais;
      if (!name) { FC.erro = 'Dê um nome.'; renderSheet(); break; }
      const c = { id: FC.id || 'c-' + uid(), nome: name, tipo: FC.tipo, cor: FC.cor };
      if (FC.indicador && FC.tipo === 'despesa') c.indicador = FC.indicador;
      const lim = catLimit({ tipo: FC.tipo, limite: moneyNum(FC.limite) });
      if (lim) {
        c.limite = lim;
        const warns = FC.avisa == null ? limitWarns(FC) : /^\d+$/.test(FC.avisa.trim()) ? +FC.avisa : 0;
        if (!(warns >= 1 && warns <= 100)) { FC.erroAvisa = 'De 1 a 100%.'; renderSheet(); break; }
        if (warns !== LIMIT_WARNS) c.limite_avisa = warns;
      }
      persist(d => { const k = d.categorias.findIndex(x => x.id === c.id); if (k >= 0) d.categorias[k] = c; else d.categorias.push(c); }, FC.id ? 'Categoria salva' : other ? ADDED : 'Categoria criada')
        .then(ok => {
          if (!ok) return;
          if (!other) { closeSheet(); return; }
          setFC(Object.assign(newCategory(c.tipo), { erro: '' }));  // A próxima do mesmo tipo
          afterTheOther('#cat-nome');
        });
      break;
    }
    case 'cat-excluir': {
      const target = FC.id;
      if (target === SALARY) break;  // O Salário é fixo
      confirm({ titulo: 'Apagar categoria?', texto: 'Os lançamentos dela ficam sem categoria.', botao: 'Apagar', perigo: true,
        acao: () => persist(d => { d.categorias = d.categorias.filter(c => c.id !== target); for (const l of [...d.lancamentos, ...d.recorrencias]) if (l.categoria === target) l.categoria = ''; }, 'Categoria apagada', true) });
      break;
    }
    // formulário de lançamento
    case 'lf-tipo': {
      const apo = v === 'aporte', kind = v === 'receita' ? 'receita' : 'despesa';
      LF.tipo = kind; LF.categoria = apo ? 'c-investimentos' : ''; LF.pagoMexido = false; Object.assign(LF, lastAccount(kind));
      if (apo && !LF.aporte && LF.repete === 'nao') LF.repete = 'mensal';
      if (!apo && LF.aporte && LF.repete === 'mensal') LF.repete = 'nao';
      LF.aporte = apo;
      if (kind === 'receita' || apo) { LF.cartao = false; LF.vinculo = ''; }
      renderSheet(); break;
    }
    case 'of-salvar': openFinanceAction({ id: draftOF('id'), segredo: draftOF('segredo'), item: draftOF('item') }, 'Banco ligado', 'Buscando o extrato…'); break;
    case 'of-trocar': openFinanceAction({ segredo: draftOF('segredo') }, 'Chave guardada', 'Testando a chave…'); break;
    case 'of-item': if (draftOF('item')) openFinanceAction({ item: draftOF('item') }, 'Banco ligado', 'Buscando o extrato…'); else { toast('Cole o itemId da conexão, como está no Meu Pluggy.'); $('#of-item').focus(); } break;
    case 'of-conta': openFinanceAction({ conta: el.dataset.k, on: el.getAttribute('aria-checked') !== 'true' }, el.getAttribute('aria-checked') === 'true' ? 'Conta deixada de fora' : 'Conta ligada'); break;
    case 'of-atualizar': openFinanceAction({ atualizar: true }, 'Extrato atualizado', 'Buscando o extrato…'); break;
    case 'of-tirar': { const b = ((S.emails && S.emails.bancos || {}).bancos || []).find(x => x.item === v); if (!b) break;
      confirm({ titulo: `Tirar ${b.nome}?`, texto: 'O extrato dele para de chegar. O que já foi lançado continua.', botao: 'Tirar', perigo: true, acao: () => openFinanceAction({ tirar: v }, 'Banco tirado') }); break; }
    case 'of-apagar': confirm({ titulo: 'Tirar as chaves?', texto: 'O extrato dos bancos para de chegar. O que já foi lançado continua.', botao: 'Tirar', perigo: true, acao: () => openFinanceAction({ apagar: true }, 'Chaves tiradas') }); break;
    case 'cot-salvar': quotesAction({ token: ($('#brapi-token') || {}).value || '' }, 'Chave guardada'); break;
    case 'cot-atualizar': toast('Buscando as cotações…'); quotesAction({ atualizar: true }, 'Cotações atualizadas'); break;
    case 'fun-on': { const on = !(S.fundos && S.fundos.ligado); fundosAcao({ ligado: on }, () => on ? 'Ligado' : 'Desligado'); break; }
    case 'fun-atualizar': toast('Buscando a cota…'); fundosAcao({ atualizar: true }, quotaToast); break;
    case 'cot-apagar': quotesAction({ apagar: true }, 'Chave tirada'); break;
    case 'en-ligar': { const v = id => ($(id) || {}).value, on = !!(S.energia && S.energia.ligado);  // o que está escrito vai junto: o campo pode ainda não ter sido guardado
      energyAction(on ? { ligado: false } : { fixo: v('#energy-fixed') || '', sensor: v('#energy-sensor') || '', preco: v('#en-preco') || '', extra: v('#en-extra') || '', ligado: true }, on ? 'Desligado' : 'Ligado'); break; }
    case 'en-atualizar': toast('Lendo o medidor…'); energyAction({ atualizar: true }, 'Conta de luz atualizada'); break;
    case 'en-hora': { const on = !!(S.energia && S.energia.hora && S.energia.hora.ligado); if (!on) toast('Buscando as distribuidoras…'); energyAction({ hora: !on }, on ? 'Desligado' : 'Ligado'); break; }
    case 'en-hour-checked': energyAction({ hora_conferida: true }, 'Conferida'); break;
    case 'en-buscar': { const where = ($('#en-onde') || {}).value || ''; if (S.energia) S.energia.onde = where; S.enBuscando = true; render(); energyAction({ buscar_preco: true, onde: where }, 'Preço do kWh preenchido'); break; }
    case 'lf-set': LF[el.dataset.k] = v; if (el.dataset.k === 'categoria') LF.catAuto = false; if (el.dataset.k === 'cadaUn') delete LF.erros.cada; if (el.dataset.k === 'repete' && !repeatsRecurring(LF)) LF.gratisOn = false; renderSheet(); break;
    case 'lf-pago': LF.pago = !!v; LF.pagoMexido = true; if ((lockedElectricity(LF) || isHourLocked(LF)) && 'valorOrig' in LF) LF.valor = LF.valorOrig; renderSheet(); break;
    case 'lf-conta': LF.conta = v; if (!accountOf(v)?.cartao) LF.cartao = false; LF.pagoMexido = LF.id ? LF.pagoMexido : false; renderSheet(); break;
    case 'lf-cartao': LF.cartao = !!v; if (!LF.id) LF.pagoMexido = false; renderSheet(); break;
    case 'lf-obs': LF.obsAberta = !LF.obsAberta; renderSheet(); break;
    case 'lf-ir': enableIncomeTax(LF); delete LF.erros.irDoc; renderSheet(); break;
    case 'lf-ir-quem': LF.irQuem = v; LF.irOutra = !v; renderSheet(); if (!v) $('#lf-ir-quem')?.focus(); break;
    case 'lf-racha': enableSplit(LF); for (const k of ['rxPagou', 'rxCom', 'rxValor']) delete LF.erros[k]; renderSheet(); break;
    case 'lf-racha-pagou': case 'lf-racha-com': {
      const k = a === 'lf-racha-com' ? 'rxCom' : 'rxPagou';
      LF[k] = v; LF[k + 'Outra'] = !v; delete LF.erros.rxPagou; delete LF.erros.rxCom;
      if (k === 'rxPagou' && v && noAccent(v) === noAccent(LF.rxCom || '')) { const o = peopleSplitting().filter(p => noAccent(p) !== noAccent(v)); LF.rxCom = o.length === 1 ? o[0] : ''; }
      renderSheet(); if (!v) $(`#${a}`)?.focus();
      break;
    }
    case 'lf-racha-quanto': LF.rxQuanto = v; delete LF.erros.rxValor; renderSheet(); if (v === 'valor') $('#lf-split-value')?.focus(); break;
    case 'lf-racha-volta': LF.rxOk = ''; renderSheet(); break;
    case 'lf-reemb': case 'lf-reemb-a': case 'lf-reemb-nome': case 'lf-reemb-quanto': case 'lf-reemb-prazo': case 'lf-reemb-abrir': refundFormAction(a, v); break;
    case 'reemb-novo': openEntry(null, Object.assign({ tipo: 'despesa' }, REFUND_NEW)); break;
    case 'reemb-pedi': case 'reemb-pedi-ok': case 'reemb-caiu': case 'reemb-entrada': case 'reemb-conta': case 'reemb-caiu-ok': case 'reemb-nao': refundAction(a, id, v); break;
    case 'avista': openCashPrice(); break;
    case 'lf-avista': openCashPrice(LF.valor, +LF.vezes || 0); break;
    case 'gratis': openFreebie(id); break;
    case 'gratis-cancelei': case 'gratis-fico': resolveFree(id, a === 'gratis-fico'); break;
    case 'lf-gratis':  // o teste vira um fixo a pagar
      LF.gratisOn = !LF.gratisOn; delete LF.erros.gratisLink;
      if (LF.gratisOn && !LF.id && !repeatsRecurring(LF)) LF.repete = 'mensal';
      if (LF.gratisOn && !LF.id) Object.assign(LF, { pago: false, pagoMexido: true });
      renderSheet(); break;
    case 'acerto-ok': fixUp(v); break;
    case 'acerto-pix': openPix(v); break;
    case 'pix-gerar': generatePix(); break;
    case 'fin': case 'fin-novo': case 'fin-editar': case 'fin-ok': case 'fin-tipo': case 'fin-juros-em': case 'fin-sac': case 'fin-valor': case 'fin-outro': case 'fin-corta': case 'fin-antecipei': case 'fin-extra':
    case 'fin-extra-corta': case 'fin-extra-ok': case 'fin-extra-apagar': case 'fin-banco': case 'fin-banco-ok': case 'fin-banco-tirar': case 'fin-apagar': finAction(a, id, v); break;
    case 'cofre': openSafe(id); break;
    case 'cofre-novo': openSafeMove(v === 'menos' ? -1 : 1); break;
    case 'cofre-mov': openSafeMove(0, id); break;
    case 'cofre-mov-ok': saveVaultMove(); break;
    case 'cofre-mov-apagar': { const m = FCOF.id, k = SAFE_BOX.id;
      persist(d => { const c = d.cofrinhos.find(x => x.id === k); if (c) c.mov = c.mov.filter(x => x.id !== m); }, 'Apagado', true).then(ok => { if (ok) closeSheet(false, true); }); break; }
    case 'cofre-quer': openWantSafe(); break;
    case 'cofre-quer-ok': saveWantsVault(); break;
    case 'cofre-quer-tirar': saveWantsVault(true); break;
    case 'cofre-apagar': { const c = findSafe(); if (c) confirm({ titulo: 'Apagar cofrinho?', texto: `Sai o cofrinho de ${asText(c.nome)}, com tudo o que entrou e saiu.`, botao: 'Apagar', perigo: true,
      acao: () => persist(d => { d.cofrinhos = d.cofrinhos.filter(x => x.id !== c.id); }, 'Cofrinho apagado', true) }); break; }
    case 'lf-cod': LF.codAberto = !(LF.codAberto ?? !!LF.codigo); renderSheet(); break;
    case 'lf-cod-cam': readWithCamera(); break;
    case 'cod-copiar': copyText(v, 'Código copiado. Cole no app do banco.'); break;
    case 'lf-desc-add': addDiscount(+v); break;
    case 'lf-desc-rm': LF.descontos.splice(+v, 1); renderSheet(); break;
    case 'lf-desc-modo': switchDiscountMode(+el.dataset.i, v); break;
    case 'lf-ler-recibo': readReceipt(); break;
    case 'desc-abrir': S.ui.descAberto = S.ui.descAberto === v ? null : v; render(); break;
    case 'lf-salvar': saveEntry(v, !!el.dataset.mais); break;
    case 'lf-duplicar': setLF(Object.assign({}, LF, { id: null, virtual: false, recorrencia: null, competencia: null, grupo: null, parcela: null, compra: '', repete: 'nao', pagoMexido: false, codigo: '', codAberto: undefined, rbPedido: '', rbFim: null, duplicando: true })); renderSheet(); break;
    case 'lf-excluir': deleteEntry(); break;
    // imagens e IA
    case 'falar': if (!readyVoice()) break; openIA(S.ui.tab === 'investimentos' ? 'invest' : 'caixa', 'voz'); break;
    case 'ia-falar': startSpeech(); break;
    case 'fala-mic': if (AIS && AIS.rec === 'on') finishSpeaking(); else startSpeech(); break;
    case 'chat': if (readyChat()) openChat(); break;
    case 'ch-enviar': if (CH) sendChat(CH.texto); break;
    case 'ch-sug': if (CH) sendChat(v, { ready: true }); break;
    case 'ch-rapidas': if (CH) { Object.assign(CH, { rapidas: !(CH.rapidas || CH.editando), editando: null, menu: false }); renderSheet(1e9); } break;
    case 'ch-ed-abrir': if (CH) { Object.assign(CH, { editando: { lista: chatQuestions().slice(), rascunho: '' }, menu: false }); renderSheet(); } break;
    case 'ch-ed-tirar': if (CH && CH.editando) { CH.editando.lista.splice(+v, 1); renderSheet(); } break;
    case 'ch-ed-por': if (CH && CH.editando && v && !CH.editando.lista.includes(v)) { CH.editando.lista.push(v); renderSheet(); } break;
    case 'ch-ed-add': newQuestion(); break;
    case 'ch-ed-dobra': if (CH && CH.editando) { editFoldAll(v); renderSheet(); } break;
    case 'ch-ed-padrao': if (CH) { storeAsked(null); CH.editando = { lista: defaultQuestions().slice(), rascunho: '' }; renderSheet(); } break;
    case 'ch-ed-pronto': if (CH && CH.editando) {
      // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
      const ed = CH.editando, t = (ed.rascunho || '').trim(), itemList = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
      storeAsked(itemList.join('\n') === defaultQuestions().join('\n') ? null : itemList);  // as da aba: seguem a aba
      CH.editando = null; renderSheet();
    } break;
    case 'ch-menu': if (CH) { CH.menu = !CH.menu; if (CH.menu) CH.rapidas = false; renderSheet(1e9); } break;
    case 'ch-antigas': olderMessages(); break;
    case 'ch-camera': attachmentOf('camera'); break;
    case 'ch-galeria': attachmentOf('galeria'); break;
    case 'ch-arquivo': attachmentOf('arquivo'); break;
    case 'ch-mais': if (CH) attachmentOf(CH.fonte || 'galeria'); break;
    case 'ch-anexo-rm': if (CH) { CH.anexos.splice(+v, 1); renderSheet(); } break;
    case 'ch-mic': if (CH && CH.rec === 'on') finishDictation(); else startDictation(); break;
    case 'ch-mic-cancelar': if (CH && CH.rec === 'on') { stopDictation(); Object.assign(CH, { rec: 'off', erro: '' }); renderSheet(); } break;
    case 'ch-abrir': openPath(v); break;
    case 'ch-ok': confirmChatAction(id, el.dataset.g); break;
    case 'ch-editar': editChatAction(id, el.dataset.g); break;
    case 'ch-nova':
      if (CH) api.chatClear().then(r => { if (CH) { Object.assign(CH, { msgs: r.mensagens || [], older: 0, erro: '' }); renderSheet(); } }).catch(e => toast(failedMsg('Não consegui começar uma nova conversa.', e)));
      break;
    case 'fala-ok': finishSpeaking(); break;
    case 'ia': if (!iaOn()) { toast('A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.'); break; } openIA(v); break;
    case 'ia-saldos': if (!iaOn()) { toast('A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.'); break; } openIA('invest', null, { saldos: true, pessoa: v || '', sobre: !!el.dataset.sobre }); break;
    case 'ias-pessoa': AIS.pessoa = v; renderSheet(); break;
    case 'ia-de': {
      if (!iaOn()) break;
      if (BENEFIT_MODES.includes(v)) { benOf(el.dataset.ini, v); break; }  // O Novo benefício, as milhas e a Nova oportunidade
      const ini = el.dataset.ini, o = { soInvest: v === 'invest', sobre: true };
      if (ini === 'voz' && !readyVoice()) break;
      // a galeria abre direto, sem trocar a janela: se desistir, continua na Nova despesa
      if (ini === 'arquivo') { chooseFile('image/*,application/pdf').then(f => { if (!f || !TOP_SHEET) return; openIA(v, 'colado', o); aiPickFile(f); }); break; }
      if (ini === 'camera') { openCamera(photos => { openIA(v, 'camera', o); aiUsePhotos(photos); }); break; }
      openIA(v, ini, o); break;
    }
    case 'ia-cam': openCamera(aiUsePhotos); break;
    case 'cam-fechar': closeCamera(); break;
    case 'cam-foto': camPhoto(); break;
    case 'cam-pronto': camReady(); break;
    case 'cam-luz': camLight(); break;
    case 'cam-galeria': camGallery(); break;
    case 'ia-arq': chooseFile('image/*,application/pdf').then(aiPickFile); break;
    case 'ia-arq-rm': AIS.arquivo = null; AIS.pedeSenha = false; AIS.senha = ''; AIS.erro = ''; renderSheet(); break;
    case 'ias-guardar': AIS.guardarSenha = AIS.guardarSenha === false; renderSheet(); break;
    case 'senha-nova': openNewPassword(); break;
    case 'senha-salvar': saveNewPassword(!!el.dataset.mais); break;
    case 'senha-apagar': api.passwordDelete(v).then(r => { S.senhas = r.senhas; render(); toast('Senha apagada'); }, e => toast(e.message)); break;
    case 'ia-ler': aiRead(); break;
    case 'extrato': openBankStatement(!!el.dataset.sobre); break;
    case 'ext-arq': chooseFile('').then(grabBankStatement); break;  // sem filtro: no celular, o OFX ficava apagado na lista
    case 'ia-voltar': AIS.etapa = 'entrada'; renderSheet(); break;
    case 'ia-marca': { const it = AIS.itens[+el.dataset.i]; it.marcado = !it.marcado; renderSheet(); break; }
    case 'ia-todos': for (const it of AIS.itens) it.marcado = v ? it.marcado || (!it.desconsiderado && !it.dup) : false; renderSheet(); break;
    case 'ia-marca-inv': { const it = AIS.invs[+el.dataset.i]; it.marcado = !it.marcado; renderSheet(); break; }
    case 'ia-salvar': saveAI(); break;
    case 'ia-outro': saveAI(true); break;
    case 'ia-fixo': openRecurringIA(+el.dataset.i); break;
    case 'ia-fixo-usar': useRecurringAI(+el.dataset.i, v); break;
    case 'ia-estava': openWasThere(+el.dataset.i); break;
    case 'ia-estava-usar': { const it = AIS && AIS.itens[+el.dataset.i]; if (it) it.separado = !v; closeSheet(false, true); break; }
    case 'iac-conta': AIS.conta = v; if (!accountOf(v)?.cartao) AIS.cartao = false;
      for (const it of AIS.itens) { it.conta = v; it.noCartao = canAICard(it) && AIS.cartao && !!accountOf(v)?.cartao && it.cartao !== false; }
      renderSheet(); break;
    case 'iac-cartao': AIS.cartao = !!v; for (const it of AIS.itens) it.noCartao = canAICard(it) && !!v && !!accountOf(it.conta)?.cartao; renderSheet(); break;
    case 'iac-banco-novo': // compras no cartão: o banco novo já vem com cartão
      openBank(null, AIS.bancoNovo || '', true);
      if (AIS.cartaoMaioria && FB) { FB.contas[0].cartao = true; FB.contas[0]._aba = 'cartoes'; renderSheet(); } // abre nos Cartões: falta o dia que fecha e vence
      break;
    case 'iac-sit': AIS.situacao = v; renderSheet(); break;
    case 'iac-futuras': AIS.futuras = !AIS.futuras; renderSheet(); break;

    case 'iai-revisar': reviseInvestItem(+el.dataset.i); break;
    case 'iae-liq': AIS.edit.r.liquidez = v; renderSheet(); break;
    case 'iae-voltar': AIS.edit = null; AIS.etapa = 'revisao'; renderSheet(); break;
    case 'iae-ok': { const r = AIS.edit.r; if (!(r.valor > 0)) { toast('Coloque o valor.'); break; }
      r.nome = String(r.nome || '').trim() || r.banco || 'Investimento'; r.taxa = Number(String(r.taxa ?? '').replace(',', '.')) || 0;
      AIS.invs[AIS.edit.k] = Object.assign(r, { marcado: true, confianca: 'alta' }); AIS.edit = null; AIS.etapa = 'revisao'; renderSheet(); break; }
    case 'mem-add':
    case 'mem-del':
      api.memoryChange(a === 'mem-add' ? { acao: 'nova', texto: ($('#mem-texto') || {}).value || '' } : { acao: 'apagar', id: el.dataset.v })
        .then(r => { S.mem = r; const field = $('#mem-texto'); if (field && a === 'mem-add') field.value = ''; render(); toast(a === 'mem-add' ? 'A IA vai lembrar' : 'Apagado da memória'); }).catch(e => toast(e.message));
      break;
    case 'falta-de-novo': requestAgain(v); if (TOP_SHEET) renderSheet(); else render(); break;
    case 'voz-verificar': S.voz = null; loadVoice(true).then(x => toast(x.pronta ? 'Passar a fala para texto: atualizado' : (x.motivo || 'Sem fala para texto'))); render(); break;
    case 'ia-verificar': S.ia = null; loadVoice(); loadIA().then(st => toast(st.pronta ? 'IA pronta' : (st.motivo || 'IA não está pronta'))); render(); break;
    case 'f-foto-add':
      chooseFile('image/*').then(async file => {
        if (!file) return;
        try { const n = await sendPhoto(file); F.fotos = [...(F.fotos || []), n]; renderSheet(); } catch (e) { toast(failedMsg('Não consegui enviar a imagem.', e)); }
      });
      break;
    case 'f-foto-rm': F.fotos = (F.fotos || []).filter(n => n !== v); renderSheet(); break;
    case 'foto-ver': viewPhoto(v); break;
    case 'inv': openInvestment(id); break;
    case 'olho': S.oculto = !S.oculto; store.set('oculto', S.oculto); render(); break;
    case 'busca-limpar': S.ui.busca = ''; render(); { const q = $('#q'); if (q) q.focus(); } break;
    case 'cx-busca-limpar': S.ui.cxBusca = ''; render(); { const q = $('#cash-q'); if (q) q.focus(); } break;
    case 'ini-busca-limpar': S.ui.agoraBusca = ''; render(); { const q = $('#home-q'); if (q) q.focus(); } break;
    case 'busca-x': { // O X limpa o campo e a lista volta inteira
      const everything = v === 'config' && hasSearch(v);
      delete SEARCHES[v];
      if (everything) render(); else { const i = $(`#app input[data-busca="${v}"]`); if (i) i.value = ''; applySearches(); }
      break;
    }
    case 'filtro': S.ui.filtro = v; S.ui.pessoa = null; saveUI(); render(); break;
    case 'pessoa-f': S.ui.pessoa = v || null; render(); break;
    case 'banco-f': S.ui.banco = v || null; render(); break;
    case 'buscar': goFetch(); break;
    case 'lado-banco': Object.assign(S.ui, { filtro: 'todos', pessoa: null, banco: v, busca: '' }); goTo('investimentos'); break;
    case 'pessoa': S.ui.filtro = 'terc'; S.ui.pessoa = v; S.ui.banco = null; goTo('investimentos'); break;
    case 'graf-comp': S.invFoco = 'divisao'; Object.assign(S.ui, { gAgrup: v, filtro: 'todos', pessoa: null, banco: null }); saveUI(); goTo('investimentos'); break;
    case 'g': {
      const k = el.dataset.k;
      if (k === 'gAnos') S.ui.gAnos = +v;
      else if (k === 'gIR') S.ui.gIR = !!v;
      else if (k === 'gSemBens') S.ui.gSemBens = !!v;
      else if (k === 'gSel') S.ui.gSel = S.ui.gSel === v ? null : v;
      else { S.ui[k] = v; if (k === 'gAgrup') S.ui.gSel = null; }
      saveUI(); render(); break;
    }
    case 'g-venc': // Vencimentos: Por ano (''), Por mês ou ‹ › (o ano), ou tocar numa coluna (sel: marca e desmarca)
      if (el.dataset.k === 'sel') S.ui.gVencSel = S.ui.gVencSel === v ? null : v;
      else { S.ui.gVenc = v; S.ui.gVencSel = null; }
      saveUI(); render(); break;
    case 'carregar-exemplo': {
      const ex = generateSample();
      persist(d => { d.bancos = ex.bancos; d.investimentos = ex.investimentos; d.lancamentos = ex.lancamentos; d.recorrencias = ex.recorrencias; d.categorias = ex.categorias; d.exemplo = true; d._hist = ex.historico; }, 'Exemplo carregado');
      break;
    }
    case 'copiar': copyField(v); break;
    case 'apagar-exemplo':
      confirm({ titulo: 'Apagar exemplo?', texto: 'Os dados de demonstração saem.', botao: 'Apagar exemplo', perigo: true,
        acao: () => persist(d => { d.bancos = []; d.investimentos = []; d.lancamentos = []; d.recorrencias = []; d.beneficios = []; d.categorias = clone(DEFAULT_CATEGORIES); d.exemplo = false; d._hist = []; }, 'Exemplo apagado') });
      break;
    case 'apagar-tudo':
      confirm({ titulo: 'Apagar tudo?', texto: `${whatGoesOut(S.d)} Uma cópia fica em Versões anteriores.`, botao: 'Apagar tudo', perigo: true,
        acao: () => persist(d => { d.bancos = []; d.investimentos = []; d.lancamentos = []; d.recorrencias = []; d.beneficios = []; d.metas = []; d.horas = []; d.cofrinhos = []; d.financiamentos = []; d.exemplo = false; d._hist = []; d._zerar = true; }, 'Tudo apagado').then(ok => { if (ok) { S.emails = undefined; loadEmails(); } }) });  // _zerar: o servidor guarda a cópia de antes na hora
      break;
    case 'tema': store.set('tema', v); applyTheme(); render(); break;  // só neste aparelho
    // escolher uma cor desliga a Cor do dia e fica com ela
    case 'cor': Object.assign(S.d.ajustes, { cor: v, cor_dia: false }); applyTheme(); render(); persist(d => { Object.assign(d.ajustes, { cor: v, cor_dia: false }); }); break;
    case 'ajuste': {
      // as chaves vêm ligadas por padrão; as de DEFAULT_DISABLED (o aviso no celular), desligadas
      const k = el.dataset.k; const nv = DEFAULT_DISABLED.has(k) ? S.d.ajustes[k] !== true : S.d.ajustes[k] === false;
      persist(d => {
        d.ajustes[k] = nv;
        // Ligou o salário por hora sem fixo: começa com o primeiro recebimento fixo
        if (k === 'hora_on' && nv && !d.recorrencias.some(r => r.id === d.ajustes.hora_fixo && r.tipo === 'receita')) {
          const r = d.recorrencias.find(x => x.tipo === 'receita'); if (r) d.ajustes.hora_fixo = r.id;
        }
      }).then(ok => {
        if (!ok) return;
        MISSING.clear();  // a chave muda o que a tela pede
        if (k === 'ia') { S.ia = null; S.uso = null; S.emails = undefined; loadVoice(); render(); }
        if (k === 'dicas') loadTips();
        if (k === 'oportunidades') { S.oport = undefined; S.promos = undefined; render(); }
        if (k === 'email' || k === 'correria' || k === 'compras' || k === 'openfinance') { S.emails = undefined; loadEmails(k !== 'correria'); }
        if (k === 'correria') { S.ia = null; loadVoice(); render(); }  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs; E no Falar
        // ligou o aviso sem ninguém escolhido: começa com quem está usando o app
        const to = { dicas_aviso: 'dicas_para', email_aviso: 'email_para', op_aviso: 'op_para', en_aviso: 'en_para', ben_auto: 'ben_para', hora_aviso: 'hora_aviso_para', conta_aviso: 'conta_aviso_para', inv_aviso: 'inv_aviso_para' }[k];
        if (to && nv && !(S.d.ajustes[to] || []).length) loadNoticePeople().then(r => {
          const me = r && r.pessoas && r.pessoas.find(p => p.eu);
          if (me && !(S.d.ajustes[to] || []).length) persist(d => { d.ajustes[to] = [me.id]; });
        });
        if (k === 'bens') loadAssets();
      });
      break;
    }
    case 'banco': openBank(id); break;
    case 'hora-aviso-dia': {  // Os dias do aviso das horas; fica pelo menos um
      const i = +v, ds = new Set(S.d.ajustes.hora_aviso_dias || [1, 2, 3, 4, 5]);
      if (ds.has(i) && ds.size === 1) { toast('Escolha pelo menos um dia.'); break; }
      if (ds.has(i)) ds.delete(i); else ds.add(i);
      persist(d => { d.ajustes.hora_aviso_dias = [...ds].sort((x, y) => x - y); }, 'Dias salvos');
      break;
    }
    case 'horas-nova': openHours(null, v || null, !!(TOP_SHEET && [buildViewHours, buildDaysWithoutHours].includes(TOP_SHEET.montar))); break;
    case 'horas-dias': openSheet(buildDaysWithoutHours); break;
    case 'horas-folga': didNoWork(v ? [v] : daysWithoutTime()); break;
    case 'horas-folga-tirar': persist(d => removeSlacks(d, [v]), 'Desfeito'); break;
    case 'horas-editar': openHours(id, null, !!(TOP_SHEET && TOP_SHEET.montar === buildViewHours)); break;
    case 'horas-ver': openViewHours(); break;
    case 'horas-salvar': saveHours(!!el.dataset.mais); break;
    case 'horas-apagar': deleteHours(); break;
    case 'hf-pausa': if (HF) {
      if (el.dataset.k) HF.cadaUn = v; else { HF.outro = v === 'outro'; if (!HF.outro) HF.pausa = +v; }
      HF.erroCada = false; followSchedule(); renderSheet();
    } break;
    case 'hv-mes': if (HV) { const n = addYm(HV.ym, +v || 0); if (n <= ymToday()) { HV.ym = n; renderSheet(); } } break;
    case 'bens': openSheet(buildAssets); break;
    case 'bens-atualizar': loadAssets(true); break;
    case 'bens-dir': { const t = assetRate(el.dataset.k), v = Math.abs(t) * +el.dataset.v; S.bensSign[el.dataset.k] = +el.dataset.v; if (!t) render(); else if (v !== t) saveAssetRate(el.dataset.k, v); break; }
    case 'b-sug': {  // Um banco comum no Novo banco
      const o = brBankByName(v);
      FB.nome = v; FB.erro = '';
      if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' }); else { delete FB.codigo; delete FB.ispb; }
      renderSheet(); break;
    }
    case 'indice': openIndex(v); break;
    case 'indices-auto': api.indices({ auto: !S.d.indices.auto }).then(d => { S.d = normalize(d); render(); }).catch(e => toast(e.message)); break;
    case 'indices-atualizar':
      markBusy(el, html`${ic('refresh')}Buscando…`);
      api.refreshIndices().then(d => { S.d = normalize(d); render(); toast(S.d.indices.erro ? 'Banco Central não respondeu. Mantive os valores.' : 'Índices atualizados'); })
        .catch(e => { toast(failedMsg('Não consegui atualizar.', e)); render(); });
      break;
    case 'relatorio': goTo('mais', null, 'relatorio'); break;
    case 'graficos': goTo('mais', null, 'graficos'); break;  // 1.159.0. A tela do relatório
    case 'rel-det': REL.detalhar = !REL.detalhar; render(); break;
    case 'relgr-horas': REL_GR.horas = !REL_GR.horas; render(); break;
    case 'relgr-ano': REL_GR.ano = v; render(); break;
    case 'relob-mostrar': REL_OB.mostrar = v; render(); break;
    case 'rel-aba': S.ui.relAba = ['ob', 'graficos'].includes(v) ? v : 'patrimonio'; saveUI(); render(); break;  // Gráficos
    case 'rel-pdf': downloadReportPdf(ev, el); break;
    case 'demo-arq': toast('Na prévia os arquivos não são baixados.'); break;
    case 'backup': api.backup().then(r => { toast(`Backup salvo em ${r.pasta}/${r.arquivo}`); S.backups = null; render(); }).catch(e => toast(failedMsg('Não consegui criar o backup.', e))); break;
    case 'importar': $('#file').click(); break;
    case 'versoes': openVersions(); break;
    case 'tables-refresh': refreshTables(); break;
    case 'dados-entendi': api.dadosEntendi().then(() => { S.d.dados = {}; render(); }).catch(e => toast(e.message)); break;
    case 'rel-de-novo': relAgain(); break;
    case 'ver-backups': openBackups(); break;
    case 'restaurar':
      confirm({ titulo: 'Restaurar esta versão?', texto: 'Os dados de agora são trocados por essa versão. Uma cópia de hoje fica guardada.', botao: 'Restaurar',
        acao: () => api.restaurar(v).then(d => { S.d = normalize(d); render(); toast('Versão restaurada'); }).catch(e => toast(e.message)) });
      break;
    case 'fechar': if (!storeSheet()) closeSheet(false, true); break;  // Com mudança, pergunta antes
    case 'folha-voltar': if (!storeSheet()) closeSheet(false, true); break;  // O ‹ da janela do CorrerIA, como o X
    case 'sair-ficar': leaveQuestion(); break;
    case 'sair-nada': break;
    case 'sair-descartar': leaveQuestion('descartar'); break;
    case 'sair-salvar': leaveQuestion('salvar', v); break;
    case 'confirmar': { const fn = TOP_SHEET && TOP_SHEET.confirmar; closeSheet(); if (fn) fn(); break; }

    // formulário de investimento
    case 'f-banco': F.banco = v; F.conta = el.dataset.conta || ''; renderSheet(); break;
    case 'f-set':
      F[el.dataset.k] = v;
      if (el.dataset.k === 'titular' && v === 'terceiros') setTimeout(() => { const i = $('[data-f="terceiro"]'); if (i && !i.value) i.focus(); }, 30);
      renderSheet(); break;
    case 'f-dividir': F.dividir = !!v; if (v && !F.partes) F.partes = F.valor ? { [F.categoria_bem || 'outros']: F.valor } : {}; renderSheet(); break;
    case 'f-tipo': {
      F.tipo = v;
      const p = kindOf(v).p;
      if (!F.id) { F.liquidez = p.liquidez; if (!F.idxEditado) { F.indexador = p.indexador; F.taxa = p.taxa; } }
      // dinheiro e bens têm rendimento próprio; saindo deles, volta o de costume do tipo
      if (v === 'bens' || v === 'dinheiro' || ['deprecia', 'parado'].includes(F.indexador)) Object.assign(F, { indexador: p.indexador, taxa: p.taxa, liquidez: p.liquidez });
      renderSheet(); break;
    }
    case 'f-idx': {
      if (F.indexador !== v) {
        F.indexador = v; F.idxEditado = true;
        const ix = idxOf(v);
        F.taxa = ix.taxa ? (v === 'cdi_pct' ? 100 : v === 'selic_mais' ? 0 : '') : 0;
        delete F.erros.taxa;
      }
      renderSheet();
      const t = $('[data-f="taxa"]'); if (t && t.value === '') t.focus();
      break;
    }
    case 'f-obs': F.obsAberta = !F.obsAberta; renderSheet(); break;
    case 'f-nb': F.novoBanco = F.novoBanco ? null : { nome: '', cor: BANK_COLORS.find(c => ![...S.d.bancos, ...F.bancosNovos].some(b => b.cor === c)) || BANK_COLORS[0] }; renderSheet(); if (F.novoBanco) $('[data-f="nb-nome"]').focus(); break;
    case 'f-nbcor': F.novoBanco.cor = v; renderSheet(); break;
    case 'f-nbok': {
      const name = (F.novoBanco.nome || '').trim();
      if (!name) { F.erros.nb = 'Dê um nome.'; renderSheet(); break; }
      const exists = S.d.bancos.find(b => b.nome.toLowerCase() === name.toLowerCase());
      if (exists) F.banco = exists.id;
      else { const nb = { id: 'b-' + uid(), nome: name, cor: F.novoBanco.cor }; F.bancosNovos.push(nb); F.banco = nb.id; }
      F.novoBanco = null; delete F.erros.nb; renderSheet(); break;
    }
    case 'f-fundo': pickFund(+v); break;
    case 'f-fundo-trocar': changeFund(); break;
    case 'f-usar-est': {
      F.valor = Math.round(todayValue({ valor: F.valor, data_valor: F.data_valor, indexador: F.indexador, taxa: F.taxa }) * 100) / 100;
      F.data_valor = iso(today()); renderSheet(); break;
    }
    case 'f-salvar': saveInvestment(!!el.dataset.mais); break;
    case 'f-duplicar':
      setF(Object.assign(F, { id: null, original: null, duplicando: true, nome: F.nome ? F.nome + ' (cópia)' : '' }));
      renderSheet(); break;
    case 'f-excluir': {
      const target = F.id, name = F.nome;
      confirm({ titulo: 'Apagar investimento?', texto: html`<b>${name}</b> sai da lista e dos gráficos. Uma cópia fica em Versões anteriores.`, botao: 'Apagar', perigo: true,
        acao: () => persist(d => { d.investimentos = d.investimentos.filter(i => i.id !== target); }, 'Investimento apagado', true) });
      break;
    }

    // banco
    case 'b-cor': FB.cor = v; renderSheet(); break;
    case 'b-salvar': saveBank(!!el.dataset.mais); break;
    case 'bc-aba': if (FB && FB.contas[+el.dataset.i]) { FB.contas[+el.dataset.i]._aba = v; renderSheet(); } break;
    case 'ben-novo': openBenefit(null); break;
    case 'lote-faltam': startBatch({ grupo: v }); break;
    case 'lote-todos': startBatch({ grupo: v, origens: batchSources(v).map(([o]) => o) }); break;
    case 'lote-parar': api.benefitsBatchStop().then(batchArrived).catch(e => toast(e.message)); break;
    case 'achado-ver': checkFind(v); break;
    case 'achado-tirar': removeFound(v); break;
    case 'ben-editar': openBenefit(id, !!el.closest('#sheets')); break;
    case 'ben-usar': useBenefit(id); break;
    case 'ben-identificar': openReadBenefits(v, true, '', true); break;
    case 'ben-ver': openViewBenefits(v); break;
    case 'meta-nova': openGoal(null); break;
    case 'meta-editar': openGoal(id); break;
    case 'fmeta-seg': if (FMETA) {
      FMETA[el.dataset.k] = v; FMETA.erro = '';
      // Investindo e Gastando são da conta: a conta fica; o Outro plano é de um fixo
      if (el.dataset.k === 'tipo' && !FMETA.origem.startsWith(v === 'plano' ? 'fixo:' : 'conta:')) FMETA.origem = '';
      goalSource(FMETA.origem); renderSheet();
    } break;
    case 'fmeta-origem': if (FMETA) { goalSource(v); renderSheet(); } break;
    case 'fmeta-cartao': if (FMETA) {
      const c = accountOf(FMETA.origem.slice(6)), q = goalCards(FMETA, c), n = v === 'nenhum' ? [] : q.includes(v) ? q.filter(x => x !== v) : q.concat(v);
      FMETA.cartoes = GOAL_CARDS.filter(x => n.includes(x)); renderSheet();
    } break;
    case 'origem-modo': { const f = sourceForm(el.dataset.f); if (f) { f.origemModo = v; if (!v || !String(f.origem || '').startsWith(v + ':')) f.origem = ''; renderSheet(); } break; }
    case 'fmeta-salvar': saveGoal(!!el.dataset.mais); break;
    case 'fmeta-excluir': { const f = FMETA; confirm({ titulo: 'Apagar oportunidade?', texto: `${asText(f.ganha)} sai da lista.`, botao: 'Apagar', perigo: true,
      acao: () => persist(d => { d.metas = d.metas.filter(x => x.id !== f.id); }, 'Oportunidade apagada', true) }); break; }
    case 'bler-meta': if (BLER && BLER.metas[+v]) { BLER.metas[+v].on = !BLER.metas[+v].on; renderSheet(); } break;
    case 'bler-prox': if (BLER && BLER.proximo) { BLER.proximo.on = !BLER.proximo.on; renderSheet(); } break;
    case 'bler-arq': chooseFile('image/*,application/pdf').then(blerPickFile); break;
    case 'bler-cam': openCamera(blerPhotos); break;
    case 'bler-arq-rm': if (BLER) { BLER.arquivo = null; BLER.erro = ''; renderSheet(); } break;
    case 'bler-ler': blerRead(); break;
    case 'bler-marca': if (BLER && BLER.itens[+v]) { BLER.itens[+v].on = !BLER.itens[+v].on; renderSheet(); } break;
    case 'bler-voltar': if (BLER) { BLER.etapa = 'entrada'; BLER.erro = ''; renderSheet(); } break;
    case 'bler-salvar': saveAndReadBenefits(); break;
    case 'bler-outro': saveAndReadBenefits(true); break;
    case 'fben-origem': if (FBEN) { FBEN.origem = v; FBEN.origemModo = null; renderSheet(); } break;
    case 'fben-cartao': if (FBEN) {
      const c = benAccount(FBEN), q = goalCards(FBEN, c), n = v === 'nenhum' ? [] : q.includes(v) ? q.filter(x => x !== v) : q.concat(v);
      FBEN.cartoes = GOAL_CARDS.filter(x => n.includes(x)); renderSheet();
    } break;
    case 'bler-origem': if (BLER) { BLER.origem = v; BLER.origemModo = null; renderSheet(); } break;
    case 'fben-seg': if (FBEN) { FBEN[el.dataset.k] = v; FBEN.erro = ''; if (el.dataset.k === 'tipo' && v === 'milhas' && FBEN.prox_unidade == null) dropMiles(FBEN); renderSheet(); } break;
    case 'fmil-lote-rm': if (FBEN) { FBEN.vencem_mais = (FBEN.vencem_mais || []).filter((_, k) => k !== +v); renderSheet(); } break;
    case 'fben-salvar': saveBenefit(!!el.dataset.mais); break;
    case 'fben-explicar': explainBenefit(); break;
    case 'fben-uso-rm': if (FBEN) { FBEN.usos = (FBEN.usos || []).filter(u => u.id !== v); renderSheet(); } break;
    case 'fben-usou': if (FBEN && FBEN.lancar) { const q = Math.round((moneyNum(FBEN.valor) || 0) * 100) / 100; if (!(q > 0)) { toast('Diga quanto usou.'); break; } const f = FBEN.lancar; closeSheet(false, true); f(q); } break;
    case 'fben-excluir': { const f = FBEN, thousand = isMiles(f); confirm({ titulo: thousand ? 'Apagar milhas?' : 'Apagar benefício?', texto: `${asText(thousand ? milesName(f) : f.nome)} sai da lista, com os ${thousand ? 'resgates' : 'usos'}.`, botao: 'Apagar', perigo: true,
      acao: () => persist(d => { d.beneficios = d.beneficios.filter(x => x.id !== f.id); }, thousand ? 'Milhas apagadas' : 'Benefício apagado', true) }); break; }
    case 'bc-add': FB.contas.push({ id: 'k-' + uid(), pessoa: '', cartao: false, fechamento: '', vencimento: '' }); renderSheet(); break;
    case 'bc-rm': FB.contas.splice(+el.dataset.i, 1); renderSheet(); break;
    case 'bc-cartao': { const c = FB.contas[+el.dataset.i]; c.cartao = !c.cartao; renderSheet(); break; }
    case 'bc-global': { const c = FB.contas[+el.dataset.i], k = el.dataset.k; if (c[k]) delete c[k]; else c[k] = 'USD'; renderSheet(); break; }
    case 'bc-moeda': { FB.contas[+el.dataset.i][el.dataset.k] = v; renderSheet(); break; }
    case 'bc-global-adic': { const c = FB.contas[+el.dataset.i], k = el.dataset.k || 'credito_global_adicional'; c[k] = !c[k]; renderSheet(); break; }
    case 'bc-debito': { const c = FB.contas[+el.dataset.i]; if (c.debito === false) delete c.debito; else c.debito = false; renderSheet(); break; }
    case 'bc-adic': { const c = FB.contas[+el.dataset.i]; c.adicionais = (c.adicionais || []).length ? [] : [{ id: 'a-' + uid(), pessoa: '', limite: '' }]; renderSheet(); break; }
    case 'bc-nivel': {
      const k = el.dataset.k, i = el.dataset.i, c = FB && FB.contas[+i];
      if (!c) break;
      if (el.dataset.v === '__outro') {
        // Outro: o campo vira texto, para escrever o nível
        c._outro = Object.assign({}, c._outro, { [k]: true });
        c[k] = '';
        renderSheet();
        setTimeout(() => { const t = $(`[data-fbc="${k}"][data-i="${i}"]`); if (t) t.focus(); }, 60);
        break;
      }
      c[k] = el.dataset.v;
      renderSheet();
      break;
    }
    case 'bc-adic-add': { const c = FB.contas[+el.dataset.i]; (c.adicionais = c.adicionais || []).push({ id: 'a-' + uid(), pessoa: '', limite: '' }); renderSheet(); break; }
    case 'bc-adic-rm': { const c = FB.contas[+el.dataset.i]; c.adicionais.splice(+el.dataset.j, 1); renderSheet(); break; }
    case 'bc-adic-mesmo': { const a = FB.contas[+el.dataset.i].adicionais[+el.dataset.j]; a.mesmo_limite = !a.mesmo_limite; renderSheet(); break; }
    case 'b-excluir': {
      // A janela conta tudo o que fica sem banco, e a compra do cartão fica no vencimento da fatura dela (sem o cartão, valeria o dia da compra: a
      // fatura aberta virava contas atrasadas e a paga mudava de mês no Caixa)
      const target = FB.id, ks = new Set((S.d.bancos.find(b => b.id === target)?.contas || []).map(c => c.id)), ofBank = l => !l.pulado && ks.has(l.conta);
      const ls = S.d.lancamentos.filter(ofBank), purchases = new Map(ls.filter(l => l.cartao).map(l => [l.id, cashDate(l)]));
      // e o fixo que já caiu numa fatura (a compra dele não está lançada) vira a conta do vencimento dela
      const ofRecurring = entriesBetween(addYm(compToday(), -2), addYm(compToday(), 3)).filter(l => l.virtual && l.cartao && ks.has(l.conta) && l.data <= iso(today()) && l.dc !== l.data);
      const ns = [S.d.investimentos.filter(i => i.banco === target).length, ls.length, S.d.recorrencias.filter(ofBank).length];
      const o = [['investimento', 'investimentos'], ['lançamento', 'lançamentos'], ['fixo', 'fixos']].map((x, k) => ns[k] && plural(ns[k], ...x)).filter(Boolean);
      confirm({ titulo: 'Apagar banco?', texto: o.length ? `${joinAnd(o)} ${ns.reduce((a, b) => a + b, 0) === 1 ? 'fica' : 'ficam'} sem banco. Dá para escolher outro depois.${ofRecurring.length || ls.some(l => l.cartao && !l.pago) ? ' As compras da fatura aberta viram contas a pagar no vencimento dela.' : ''}` : 'O banco sai da lista.', botao: 'Apagar', perigo: true,
        acao: () => persist(d => {
          d.bancos = d.bancos.filter(b => b.id !== target);
          d.investimentos.forEach(i => { if (i.banco === target) i.banco = ''; });
          for (const l of ofRecurring) {
            if (d.lancamentos.some(x => x.recorrencia === l.recorrencia && x.competencia === l.competencia)) continue;
            const x = materialize(l);
            purchases.set(x.id, l.dc);
            d.lancamentos.push(x);
          }
          for (const l of d.lancamentos) {
            const v = ks.has(l.conta) && purchases.get(l.id);
            if (v && v !== l.data) { l.obs = [l.obs, `Compra de ${fData(pData(l.data))}`].filter(Boolean).join(' · '); l.data = v; }
          }
          for (const l of [...d.lancamentos, ...d.recorrencias]) if (ks.has(l.conta)) { l.conta = ''; l.cartao = false; }
        }, 'Banco apagado', true) });
      break;
    }

    // índice
    case 'i-salvar': {
      const val = parseNum($('#i-v').value);
      if (isNaN(val)) { toast('Valor inválido'); break; }
      api.indices({ [v]: val }).then(d => { S.d = normalize(d); closeSheet(); render(); toast('Índice atualizado'); }).catch(e => toast(e.message));
      break;
    }
    default: break;
  }
});
