/* O clique em cada botão da tela. */
import { gerarExemplo } from "../api/demo-data.js";
import { FALTA, naoDeu, pedirDeNovo } from "../api/server.js";
import { semPularUso } from "../components/ai-usage.js";
import { abrirCamera, camFoto, camGaleria, camLuz, camPronto, fecharCamera } from "../components/camera.js";
import { dcAcao, ic } from "../components/date-field.js";
import { irBuscar } from "../components/nav.js";
import { enviarFoto, escolherArquivo, semAcento, verFoto } from "../components/photos.js";
import { BUSCA, DESLIGADAS_PADRAO, aplicarBuscas, iaOn, maisTela, temBusca } from "../components/search.js";
import { FOLHA, abrirFolha, confirmar, fecharFolha, guardaFolha, pintarFolha, sairDaPergunta } from "../components/sheet.js";
import { fechadas } from "../components/tabs-and-folds.js";
import { IAS, carregarIA, carregarVoz, comecarFala, terminarFala, vozPronta } from "../components/voice.js";
import { CATEGORIAS_PADRAO, acharLanc, addYm, aportesFixos, compHoje, contaDe, dataCaixa, ehRec, lancamentosEntre, materializar, novoAporte, proximaYm, recebimentosFixos, temDescontos, temPartes, ymHoje } from "../helpers/cash-math.js";
import { clone, fData, hoje, iso, numDinheiro, pData, parseNum, plural, store, uid } from "../helpers/format.js";
import { bancoDe, idxDe, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { abrirEstava, abrirExtrato, abrirIA, extratoPegar, iaLer, iaPegarArquivo, iaUsarFotos } from "../screens/ai-reader.js";
import { podeCartaoIA, revisarItemInvest, salvarIA } from "../screens/ai-review.js";
import { ABERTOS, FB, abrirBanco, bancoBrPorNome, salvarBanco } from "../screens/bank-form.js";
import { conferirAchado, loteChegou, loteComecar, origensLote, tirarAchado } from "../screens/benefit-cards.js";
import { ADICIONADO, FBEN, abrirBeneficio, abrirVerBeneficios, contaBen, depoisDoOutro, explicarBeneficio, formOrigem, salvarBeneficio, soltarMilhas, usarBeneficio } from "../screens/benefit-form.js";
import { BLER, abrirLerBeneficios, benDe, blerFotos, blerLer, blerPegarArquivo, salvarLerBeneficios } from "../screens/benefits-reader.js";
import { CARTOES_META, cartoesMeta, ehMilhas, nomeMilhas } from "../screens/benefits.js";
import { bankNoticeAction } from "../screens/bank-notices.js";
import { FREM, abrirEmail, abrirFixoIA, abrirMenuEmail, abrirRemetente, aplicarEmails, carregarEmails, emailAcao, emailDeAdicionar, mailAcao, openFinanceAcao, rascOF, salvarRemetente, usarFixoIA } from "../screens/bill-emails.js";
import { CAT_ANO, CAT_PER, abrirMesCat, limiteCat, setCAT_ANO, ymOk } from "../screens/cash-categories.js";
import { COFRE, FCOF, abrirCofre, abrirContasAno, abrirMovCofre, abrirPeriodo, abrirPix, abrirQuerCofre, acertar, acharCofre, aplicarPeriodo, contasDoAno, gerarPix, salvarMovCofre, salvarQuerCofre } from "../screens/cash-flow.js";
import { LT, alternarAlto, lselAlterar, lselApagar, lselComecar, lselFim, lselSalvar, mesCaixa } from "../screens/cash.js";
import { abrirOrdemGraficos, mostrarGrafico, voltarOrdem } from "../screens/charts.js";
import { CH, abrirCaminho, abrirChat, anexoDe, chatPronto, comecarDitado, confirmarAcaoChat, edDobrar, editarAcaoChat, enviarChat, guardarPerguntas, pararDitado, perguntaNova, perguntasChat, perguntasPadrao, terminarDitado } from "../screens/chat.js";
import { energiaAcao } from "../screens/energy.js";
import { changeFund, fundosAcao, pickFund, quotaToast } from "../screens/fund-quotas.js";
import { LF, MODOS_BEN, REEMB_NOVO, abrirEscolhaBen, abrirEscolhaNovo, abrirLancamento, acaoFormReemb, ligarIR, ligarRacha, luzTravada, pessoasRacha, repeteFixo, round2, setLF, ultimaConta } from "../screens/entry-form-parts.js";
import { excluirLanc, lerComCamera, salvarLanc } from "../screens/entry-form.js";
import { FMETA, abrirMeta, origemMeta, salvarMeta } from "../screens/goals.js";
import { abrirGratis, resolverGratis } from "../screens/home.js";
import { carregarBens, montarBens } from "../screens/house-goods.js";
import { addDesconto, lerRecibo, trocarModoDesc } from "../screens/income-deductions.js";
import { AP, F, TR, abrirAplicar, abrirIndice, abrirInvestimento, abrirTransferir, confirmarAplicar, confirmarTransferir, salvarInvestimento, setF } from "../screens/investment-form.js";
import { abrirHorizonte, aplicarHorizonte } from "../screens/investments-charts.js";
import { abrirReserva } from "../screens/investments.js";
import { OP_TODAS, carregarOport, setOP_TODAS } from "../screens/opportunities.js";
import { AJ, FC, PF, PG, abrirAjuste, abrirCategoria, abrirPagar, categoriaNova, confirmarAjuste, confirmarFatura, confirmarPagar, pagarFatura, setFC } from "../screens/pay.js";
import { carregarPromos } from "../screens/promotions.js";
import { abrirAVista, abrirFormFin, acaoFin } from "../screens/purchase-simulator.js";
import { abrirSenhaNova, cotacoesAcao, salvarSenhaNova } from "../screens/quotes-and-passwords.js";
import { acaoReemb } from "../screens/refunds.js";
import { REL, REL_GR, REL_OB, baixarPdfRelatorio, relDeNovo } from "../screens/report.js";
import { HF, HV, abrirHoras, abrirVerHoras, apagarHoras, diasSemHoras, horaTravada, montarDiasSemHoras, montarVerHoras, naoTrabalhei, salvarHoras, seguirHorario, tirarFolgas } from "../screens/salary-hours.js";
import { abrirDicaAnual, carregarDicas, confirmarDicaAnual, juntarE } from "../screens/saving-tips.js";
import { abrirBackups, abrirVersoes, oQueSai, refreshTables } from "../screens/settings-data.js";
import { antesTxt, carregarPessoasAviso, copiarTexto, freqDicas } from "../screens/settings.js";
import { mudarAcesso } from "../shared/access.js";
import { copiarCampo } from "../shared/copy-field.js";
import { emTexto, html, markBusy, travar } from "../shared/lit.js";
import { dobrarLado } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { $, CORES_BANCO, taxaBem } from "./constants.js";
import { FAIXA_ALVO, salvarTaxaBem } from "./events-input.js";
import { MAIS_ANCORA, irPara, render } from "./render.js";
import { api, persistir } from "./save.js";
import { S, SALARIO, normalizar, salvarUI } from "./state.js";
import { aplicarTema } from "./theme.js";

/* ------------------------------------------------------------------ eventos */
document.addEventListener('click', ev => {
  const el = ev.target.closest('[data-a]');
  if (!el) return;
  const a = el.dataset.a, v = el.dataset.v, id = el.dataset.id;
  switch (a) {
    case 'tab': { // a barra de baixo (Mais abre o menu) ou um atalho para um quadro de Mais
      const al = v === 'mais' && MAIS_ANCORA[el.dataset.ancora];
      if (al && al[1]) S.ui.maisAba = al[1];
      irPara(v, el.dataset.ancora, al ? al[0] : '');
      break;
    }
    case 'mais-tela': irPara('mais', null, v); break;
    case 'lado-dobrar': dobrarLado(); break;
    case 'mais-volta': irPara('mais'); break;
    case 'dc': case 'dc-cal': case 'dc-mes': case 'dc-meses': case 'dc-ir': dcAcao(a, id, v || ''); break;
    case 'novo':
      // Em Mais › Bancos, um banco; em Mais › Benefícios, um benefício: em Categorias, uma
      if (S.ui.tab === 'mais' && S.ui.maisTela === 'bancos') abrirBanco(null);
      else if (maisTela() === 'financia') abrirFormFin();
      else if (maisTela() === 'reembolsos') abrirLancamento(null, Object.assign({ tipo: 'despesa' }, REEMB_NOVO));
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'categorias') abrirCategoria(null, 'despesa');
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'beneficios') abrirEscolhaBen();  // Benefício ou oportunidade
      else if (S.ui.tab === 'mais' && S.ui.maisTela === 'caixa') abrirLancamento(null, { tipo: 'despesa', repete: 'mensal' });
      // O banco escolhido nos Filtros também vem junto
      else if (S.ui.tab === 'investimentos') abrirInvestimento(null, Object.assign({}, S.ui.filtro === 'terc' && S.ui.pessoa ? { titular: 'terceiros', terceiro: S.ui.pessoa } : {},
        S.ui.banco && S.ui.banco !== '-' && bancoDe(S.ui.banco) ? { banco: S.ui.banco } : {}));
      else if (S.ui.tab === 'caixa') abrirLancamento(null, { tipo: S.ui.cxFiltro === 'entradas' ? 'receita' : 'despesa' });
      else abrirEscolhaNovo();
      break;
    case 'novo-inv': abrirInvestimento(null); break;
    case 'lanc-novo': abrirLancamento(null, { tipo: v === 'receita' ? 'receita' : 'despesa' }); break;
    // A Nova despesa já em Todo mês
    case 'fixo-novo': abrirLancamento(null, { tipo: 'despesa', repete: 'mensal' }); break;
    case 'lanc': abrirLancamento(id); break;
    case 'lsel-comecar': lselComecar(); break;
    case 'lsel-fim': lselFim(); break;
    case 'lsel-marcar': if (S.lsel) { if (S.lsel.has(id)) S.lsel.delete(id); else S.lsel.add(id); render(); } break;
    case 'lsel-todos': { const P = S.lselPodem || [], todos = P.length && P.every(x => S.lsel.has(x)); S.lsel = new Set(todos ? [] : P); render(); break; }
    case 'lsel-alterar': lselAlterar(); break;
    case 'lsel-apagar': lselApagar(); break;
    case 'lt-set': if (LT) { LT[el.dataset.k] = v; pintarFolha(); } break;
    case 'lt-ok': lselSalvar(); break;
    case 'lanc-pagar': {
      const l = acharLanc(id);
      if (l && ehRec(l) && (temPartes(l) || temDescontos(l))) { abrirLancamento(id); Object.assign(LF, { pago: true, pagoMexido: true, descAberto: true, confirmando: true }); pintarFolha(); }
      else abrirPagar(id);
      break;
    }
    case 'pg-ok': confirmarPagar(); break;
    case 'inv-aplicar': abrirAplicar(v); break;
    case 'inv-transferir': abrirTransferir(v); break;
    case 'tr-para': TR.para = v; if (TR.erro === 'para') TR.erro = ''; pintarFolha(); break;
    case 'tr-tudo': { const de = S.d.investimentos.find(i => i.id === TR.de); if (de) { TR.valor = round2(valorHoje(de)); TR.erro = ''; } pintarFolha(); break; }
    case 'tr-apagar': TR.apagar = !!v; pintarFolha(); break;
    case 'tr-ok': confirmarTransferir(); break;
    case 'ap-destino': AP.destino = v; pintarFolha(); break;
    case 'ap-modo': if (AP.modo !== v) { Object.assign(AP, { modo: v, valor: 0, total: 0, erro: '' }); pintarFolha(); requestAnimationFrame(() => { const x = $('#ap-v'); if (x) x.focus(); }); } break;
    case 'ap-conta': AP.conta = v; pintarFolha(); break;
    case 'ap-ok': confirmarAplicar(); break;
    case 'pg-inv': PG.inv = v; PG.erroInv = ''; pintarFolha(); break;
    case 'lf-inv': LF.investimento = v; LF.erroInv = ''; delete LF.erros.investimento; pintarFolha(); break;
    case 'fatura-abrir': S.ui.faturaAberta = S.ui.faturaAberta === v ? null : v; render(); break;
    case 'fatura-pagar': pagarFatura(v); break;
    case 'pf-ok': confirmarFatura(); break;
    case 'pf-compras': PF.compras = !PF.compras; pintarFolha(); break;
    case 'cx-ajuste': abrirAjuste(); break;
    case 'aj-ok': confirmarAjuste(); break;
    case 'aj-sinal': if (AJ) { AJ.neg = v === '-'; pintarFolha(); } break;
    case 'cx-modo': S.ui.cxModo = v; S.ui.cxSel = null; salvarUI(); render(); break;
    case 'cx-mes': S.ui.cxMes = +v === 0 ? null : addYm(mesCaixa(), +v); S.ui.faturaAberta = null; S.ui.cxSel = null; render(); break;
    case 'comp-modo': {
      // No salário, sem escolha, o primeiro recebimento fixo
      const fx = v === 'salario' && !recebimentosFixos().some(r => r.id === S.d.ajustes.mes_fixo) ? (recebimentosFixos()[0] || {}).id || '' : null;
      persistir(d => { d.ajustes.mes_fecha = v; if (fx !== null) d.ajustes.mes_fixo = fx; },
        { ultimo: 'O mês fecha no último dia', dia: 'O mês fecha num dia fixo', salario: 'O mês fecha no salário' }[v]).then(ok => { if (ok) { S.ui.cxMes = null; S.previsaoRev = null; render(); } });
      break;
    }
    case 'cx-filtro': S.ui.cxFiltro = v; salvarUI(); render(); break;
    case 'cx-agrupar': store.set('agrupar', { ...store.get('agrupar', {}), caixa: v }); render(); break;
    case 'inv-agrupar': store.set('agrupar', { ...store.get('agrupar', {}), invest: v }); render(); break;
    case 'inv-grupo': { const f = new Set(store.get('inv-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('inv-grupos', [...f]); render(); break; }
    case 'uso-por': { const g = store.get('agrupar', {}); g.uso = v; store.set('agrupar', g); semPularUso(render); break; }
    case 'agrupar-dobra': { alternarAlto('agrupar-fechado', v); if (v === 'uso') { semPularUso(render); break; } render(); break; }
    case 'nov-antes': S.novAntes = !S.novAntes; render(); break;  // As Versões anteriores do Novidades da versão
    case 'filtros-dobra': alternarAlto('filtros-fechado', v); render(); break;
    case 'cx-grupo': { const f = new Set(store.get('cx-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('cx-grupos', [...f]); render(); break; }
    case 'cx-periodo': if (v === 'outro') abrirPeriodo(); else { S.ui.cxPeriodo = v; salvarUI(); render(); } break;
    case 'cat-per': if (v === 'outro') abrirMesCat(); else if (CAT_PER.some(([k]) => k === v)) { S.ui.catPer = v; S.ui.cxSel = null; salvarUI(); render(); } break;
    case 'cat-ano': setCAT_ANO(CAT_ANO + (+v)); pintarFolha(); break;
    case 'cat-mes': if (ymOk(v)) { Object.assign(S.ui, { catPer: 'outro', catMes: v, cxSel: null }); salvarUI(); fecharFolha(); render(); } break;
    case 'cx-per-pre': aplicarPeriodo(...v.split(',')); break;
    case 'cx-per-ok': aplicarPeriodo($('#per-atras').value, $('#per-frente').value); break;
    case 'g-anos-outro': abrirHorizonte(); break;
    case 'g-anos-pre': aplicarHorizonte(v); break;
    case 'g-anos-ok': aplicarHorizonte($('#hz-anos').value); break;
    case 'mais-aba': S.ui.maisAba = v; if (v === 'dados') S.backups = null; salvarUI(); render(); { const t = $('.mais-abas'); if (t && t.getBoundingClientRect().top < 0) t.scrollIntoView({ block: 'start' }); } break;
    case 'uso-dia': S.usoSel = v; render(); break;
    case 'bk-restaurar':
      confirmar({ titulo: 'Restaurar backup?', texto: html`Os dados de agora são trocados pelos do backup <b>${v}</b>. Antes, o GerencIA guarda uma cópia do que existe hoje em Versões anteriores.`, botao: 'Restaurar',
        acao: () => api.restaurarBackup(v).then(d => { S.d = normalizar(d); if (FOLHA) fecharFolha(); render(); toast('Backup restaurado'); }).catch(e => toast(naoDeu('Não consegui restaurar.', e))) });
      break;
    // Os Gastos e os Recebimentos por categoria juntos na tela; a parte tocada guarda de qual dos dois é (data-t)
    case 'cx-sel': { const k = `${el.dataset.t || 'despesa'}:${v}`; S.ui.cxSel = S.ui.cxSel === k ? null : k; render(); break; }
    case 'cx-ir': S.ui.cxModo = 'lista'; S.ui.cxMes = null; S.ui.cxFiltro = v || 'tudo'; irPara('caixa'); break;
    case 'inv-modo': S.invFoco = v; if (S.ui.tab !== 'investimentos') irPara('investimentos'); else render(); break;
    case 'escolha': { const o = FOLHA && FOLHA.opcoes && FOLHA.opcoes[+v]; fecharFolha(); if (o) o.acao(); break; }
    case 'fixo': { const r = S.d.recorrencias.find(x => x.id === id); if (r) abrirLancamento(`v:${r.id}:${proximaYm(r)}`); break; }
    case 'dica-anual': abrirDicaAnual(v); break;
    case 'aporte-ajustar': { const fx = aportesFixos(); if (fx.length === 1) abrirLancamento(`v:${fx[0].id}:${proximaYm(fx[0])}`); else irPara('mais', 'fixos', 'caixa'); break; }
    case 'aporte-novo': novoAporte(); break;
    case 'reserva-ajustar': abrirReserva(); break;
    case 'reserva-meta': S.resOutro = false; persistir(d => { d.ajustes.reserva_meta = +v; }); break;
    case 'reserva-outro': S.resOutro = true; pintarFolha(); break;
    case 'ano-ajustar': abrirContasAno(); break;
    case 'ano-guardar': {
      const c = contasDoAno();
      if (c && c.inv) abrirLancamento(null, { tipo: 'despesa', aporte: true, categoria: 'c-investimentos', repete: 'mensal', cartao: false, descricao: 'Contas do ano', valor: c.faltaMes, investimento: c.inv.id, anoInv: c.inv.id });
      break;
    }
    case 'ano-inv': persistir(d => { d.ajustes.ano_inv = v; }); break;
    case 'ano-conta': { const k = el.dataset.k; persistir(d => { const l = d.ajustes.ano_conta || []; d.ajustes.ano_conta = l.includes(k) ? l.filter(x => x !== k) : l.concat(k); }); break; }
    case 'dica-fora': persistir(d => { d.ajustes.dicas_fora = [...new Set([...(d.ajustes.dicas_fora || []), v])].slice(-200); }, 'Dica dispensada'); break;
    // As Categorias com o seu período; o mês da dica no Outro (ou o Mês atual e o Mês passado, quando é um deles)
    case 'dica-cat': S.ui.cxModo = 'categorias'; Object.assign(S.ui, v === compHoje() ? { catPer: 'mes' } : v === addYm(compHoje(), -1) ? { catPer: 'passado' } : { catPer: 'outro', catMes: v }); salvarUI(); irPara('caixa'); break;
    // O aviso do limite: a categoria escolhida no Categorias deste mês (o cartão aberto, se estava fechado)
    case 'cat-limite': {
      Object.assign(S.ui, { cxModo: 'categorias', catPer: 'mes', cxSel: `despesa:${v}` });
      fechadas().delete('cx-por-categoria');
      irPara('caixa');
      const e = $('#app .comp.on');
      if (e) e.scrollIntoView({ block: 'center' });
      break;
    }
    case 'dicas-conferir': if (S.dicas) S.dicas.conferindo = true; render(); carregarDicas(true); break;
    case 'op-conferir': if (S.oport) S.oport.conferindo = true; render(); carregarOport(true); break;
    case 'op-todas': setOP_TODAS(!OP_TODAS); render(); break;
    case 'op-grupo': { const f = new Set(store.get('op-grupos', [])); f.has(v) ? f.delete(v) : f.add(v); store.set('op-grupos', [...f]); render(); break; }
    case 'op-alvo-limpar': { const k = el.dataset.k; if (FAIXA_ALVO[k] && S.d.ajustes[k] != null) persistir(d => { d.ajustes[k] = null; }, 'Alvo tirado'); break; }
    case 'promo-conferir': if (S.promos) S.promos.conferindo = true; render(); carregarPromos(true); break;
    case 'op-testar': api.oportTestar().then(r => toast(r.passam ? 'Aviso enviado para o seu celular.' : 'Aviso enviado para o seu celular (nada no alvo agora).'), e => toast(e.message)); break;
    case 'dicas-voltar': persistir(d => { d.ajustes.dicas_fora = []; }, 'Dicas de volta'); break;
    case 'dicas-freq': persistir(d => { d.ajustes.dicas_freq = freqDicas(v); }); break;
    case 'en-cada': persistir(d => { d.ajustes.en_cada = Number(v) || 0; }); break;
    case 'ben-dias': persistir(d => { d.ajustes.ben_dias = Number(v) || 30; }, `A cada ${v} dias`); break;
    case 'conta-dias': persistir(d => { d.ajustes.conta_aviso_dias = +v; }, antesTxt(+v)); break;
    case 'aviso-hora': { const k = el.dataset.k; if (v !== S.d.ajustes[k]) persistir(d => { d.ajustes[k] = v; }, 'Horário salvo'); break; }
    case 'acesso-todos': if (S.acesso.todos !== !!v) mudarAcesso({ todos: !!v }, v ? 'Todos da casa abrem o GerencIA' : 'Só quem você escolher abre o GerencIA'); break;
    case 'acesso-quem': { const u = S.acesso.logins.find(x => x.id === v);
      if (u && !u.admin) mudarAcesso({ quem: S.acesso.logins.filter(x => (x.id === v ? !x.pode : x.pode) && !x.admin).map(x => x.id) }, u.pode ? `${u.nome} não abre mais o GerencIA` : `${u.nome} abre o GerencIA`); break; }
    case 'aviso-pessoa': { const k = ['email_para', 'op_para', 'en_para', 'ben_para', 'hora_aviso_para', 'conta_aviso_para', 'inv_aviso_para'].includes(el.dataset.k) ? el.dataset.k : 'dicas_para'; persistir(d => { const p = new Set(d.ajustes[k] || []); if (p.has(v)) p.delete(v); else p.add(v); d.ajustes[k] = [...p]; }); break; }
    case 'email-abrir': abrirEmail(v); break;
    case 'email-ignorar': { const s = IAS || {}; fecharFolha(); if (s.email) emailAcao('ignorar', s.email, s.celular ? 'Compras ignoradas' : 'Fatura ignorada', s.vistas); break; }
    case 'compra-cel': { const phone = el.dataset.k; persistir(d => { const f = d.ajustes.compras_fora || []; d.ajustes.compras_fora = f.includes(phone) ? f.filter(x => x !== phone) : [...f, phone]; }).then(ok => { if (ok) carregarEmails(); }); break; }
    case 'bank-notices': case 'bank-notice-yes': case 'bank-notice-no': case 'bank-notices-dismiss': case 'bank-notice-forget': bankNoticeAction(a, id); break;
    case 'email-ler': emailAcao('ler', v, 'Lendo com IA'); break;
    case 'mail-nova': S.mailNova = true; render(); break;
    case 'mail-salvar': { const r = k => String(($('#mail-' + k) || {}).value || '').trim();
      mailAcao({ email: r('email'), senha: r('senha'), servidor: $('#mail-serv').hidden ? '' : r('servidor') }, 'Conta de e-mail ligada', 'Testando a senha…'); break; }
    case 'mail-tirar': { const c = ((S.emails && S.emails.caixas) || []).find(x => x.id === v); if (!c) break;
      confirmar({ titulo: 'Tirar esta conta?', texto: 'As faturas de ' + c.nome + ' param de chegar. As que já chegaram continuam.', botao: 'Tirar', perigo: true, acao: () => mailAcao({ tirar: v }, 'Conta tirada') }); break; }
    case 'email-procurar': travar(el); api.emailProcurar().then(aplicarEmails, e => { el.disabled = false; toast(e.message); }); break;
    case 'email-de-add': emailDeAdicionar(); break;
    case 'email-de-rm': persistir(d => { d.ajustes.email_de = (d.ajustes.email_de || []).filter(x => x !== v); }); break;
    case 'email-remetente': abrirRemetente(v); break;
    case 'email-menu': abrirMenuEmail(v); break;
    case 'recolher': if (ABERTOS.has(v)) ABERTOS.delete(v); else ABERTOS.add(v); if (el.closest('#folhas')) pintarFolha(); else render(); break;
    case 'email-regra-rm': persistir(d => { d.ajustes.email_remetentes = (d.ajustes.email_remetentes || []).filter(r => r.de !== v); }, 'Regra tirada').then(ok => { if (ok) carregarEmails(true); }); break;
    case 'frem-de': if (FREM) { FREM.de = v; pintarFolha(); } break;
    case 'frem-acao': if (FREM) { FREM.acao = v; FREM.erro = ''; pintarFolha(); } break;
    case 'frem-salvar': if (FREM) salvarRemetente(); break;
    case 'aviso-testar': travar(el); api.avisoTestar(v).then(() => toast('Aviso enviado para o seu celular.'), e => toast(e.message)).finally(() => { el.disabled = false; }); break;
    case 'da-ok': confirmarDicaAnual(); break;
    case 'categoria': abrirCategoria(id); break;
    case 'categoria-nova': abrirCategoria(null, v); break;
    case 'cat-tipo': FC.tipo = v; pintarFolha(); break;
    case 'cat-cor': FC.cor = v; pintarFolha(); break;
    case 'cat-ind': FC.indicador = v; pintarFolha(); break;  // O No CorrerIA
    case 'graf-ordem': abrirOrdemGraficos(); break;  // Gráficos › Ordem dos cartões
    case 'agora-ordem': abrirOrdemGraficos('agora'); break;  // Agora › Ordem dos cartões
    case 'graf-mostrar': mostrarGrafico(v, el.dataset.q); break;
    case 'rel-ordem': abrirOrdemGraficos('relatorio'); break;  // A da aba aberta do Relatório
    case 'graf-ordem-voltar': voltarOrdem(el.dataset.q); break;
    case 'cat-salvar': {
      const nome = FC.id === SALARIO ? 'Salário' : (FC.nome || '').trim(), outro = !FC.id && !!el.dataset.mais;
      if (!nome) { FC.erro = 'Dê um nome.'; pintarFolha(); break; }
      const c = { id: FC.id || 'c-' + uid(), nome, tipo: FC.tipo, cor: FC.cor };
      if (FC.indicador && FC.tipo === 'despesa') c.indicador = FC.indicador;
      const lim = limiteCat({ tipo: FC.tipo, limite: numDinheiro(FC.limite) });
      if (lim) c.limite = lim;
      persistir(d => { const k = d.categorias.findIndex(x => x.id === c.id); if (k >= 0) d.categorias[k] = c; else d.categorias.push(c); }, FC.id ? 'Categoria salva' : outro ? ADICIONADO : 'Categoria criada')
        .then(ok => {
          if (!ok) return;
          if (!outro) { fecharFolha(); return; }
          setFC(Object.assign(categoriaNova(c.tipo), { erro: '' }));  // A próxima do mesmo tipo
          depoisDoOutro('#cat-nome');
        });
      break;
    }
    case 'cat-excluir': {
      const alvo = FC.id;
      if (alvo === SALARIO) break;  // O Salário é fixo
      confirmar({ titulo: 'Apagar categoria?', texto: 'Os lançamentos dela ficam sem categoria.', botao: 'Apagar', perigo: true,
        acao: () => persistir(d => { d.categorias = d.categorias.filter(c => c.id !== alvo); for (const l of [...d.lancamentos, ...d.recorrencias]) if (l.categoria === alvo) l.categoria = ''; }, 'Categoria apagada', true) });
      break;
    }
    // formulário de lançamento
    case 'lf-tipo': {
      const apo = v === 'aporte', tipo = v === 'receita' ? 'receita' : 'despesa';
      LF.tipo = tipo; LF.categoria = apo ? 'c-investimentos' : ''; LF.pagoMexido = false; Object.assign(LF, ultimaConta(tipo));
      if (apo && !LF.aporte && LF.repete === 'nao') LF.repete = 'mensal';
      if (!apo && LF.aporte && LF.repete === 'mensal') LF.repete = 'nao';
      LF.aporte = apo;
      if (tipo === 'receita' || apo) { LF.cartao = false; LF.vinculo = ''; }
      pintarFolha(); break;
    }
    case 'of-salvar': openFinanceAcao({ id: rascOF('id'), segredo: rascOF('segredo'), item: rascOF('item') }, 'Banco ligado', 'Buscando o extrato…'); break;
    case 'of-trocar': openFinanceAcao({ segredo: rascOF('segredo') }, 'Chave guardada', 'Testando a chave…'); break;
    case 'of-item': if (rascOF('item')) openFinanceAcao({ item: rascOF('item') }, 'Banco ligado', 'Buscando o extrato…'); else { toast('Cole o itemId da conexão, como está no Meu Pluggy.'); $('#of-item').focus(); } break;
    case 'of-conta': openFinanceAcao({ conta: el.dataset.k, on: el.getAttribute('aria-checked') !== 'true' }, el.getAttribute('aria-checked') === 'true' ? 'Conta deixada de fora' : 'Conta ligada'); break;
    case 'of-atualizar': openFinanceAcao({ atualizar: true }, 'Extrato atualizado', 'Buscando o extrato…'); break;
    case 'of-tirar': { const b = ((S.emails && S.emails.bancos || {}).bancos || []).find(x => x.item === v); if (!b) break;
      confirmar({ titulo: `Tirar ${b.nome}?`, texto: 'O extrato dele para de chegar. O que já foi lançado continua.', botao: 'Tirar', perigo: true, acao: () => openFinanceAcao({ tirar: v }, 'Banco tirado') }); break; }
    case 'of-apagar': confirmar({ titulo: 'Tirar as chaves?', texto: 'O extrato dos bancos para de chegar. O que já foi lançado continua.', botao: 'Tirar', perigo: true, acao: () => openFinanceAcao({ apagar: true }, 'Chaves tiradas') }); break;
    case 'cot-salvar': cotacoesAcao({ token: ($('#brapi-token') || {}).value || '' }, 'Chave guardada'); break;
    case 'cot-atualizar': toast('Buscando as cotações…'); cotacoesAcao({ atualizar: true }, 'Cotações atualizadas'); break;
    case 'fun-on': { const on = !(S.fundos && S.fundos.ligado); fundosAcao({ ligado: on }, () => on ? 'Ligado' : 'Desligado'); break; }
    case 'fun-atualizar': toast('Buscando a cota…'); fundosAcao({ atualizar: true }, quotaToast); break;
    case 'cot-apagar': cotacoesAcao({ apagar: true }, 'Chave tirada'); break;
    case 'en-ligar': { const v = id => ($(id) || {}).value, on = !!(S.energia && S.energia.ligado);  // o que está escrito vai junto: o campo pode ainda não ter sido guardado
      energiaAcao(on ? { ligado: false } : { fixo: v('#en-fixo') || '', sensor: v('#en-sensor') || '', preco: v('#en-preco') || '', extra: v('#en-extra') || '', ligado: true }, on ? 'Desligado' : 'Ligado'); break; }
    case 'en-atualizar': toast('Lendo o medidor…'); energiaAcao({ atualizar: true }, 'Conta de luz atualizada'); break;
    case 'en-hora': { const on = !!(S.energia && S.energia.hora && S.energia.hora.ligado); if (!on) toast('Buscando as distribuidoras…'); energiaAcao({ hora: !on }, on ? 'Desligado' : 'Ligado'); break; }
    case 'en-hour-checked': energiaAcao({ hora_conferida: true }, 'Conferida'); break;
    case 'en-buscar': { const onde = ($('#en-onde') || {}).value || ''; if (S.energia) S.energia.onde = onde; S.enBuscando = true; render(); energiaAcao({ buscar_preco: true, onde }, 'Preço do kWh preenchido'); break; }
    case 'lf-set': LF[el.dataset.k] = v; if (el.dataset.k === 'categoria') LF.catAuto = false; if (el.dataset.k === 'cadaUn') delete LF.erros.cada; if (el.dataset.k === 'repete' && !repeteFixo(LF)) LF.gratisOn = false; pintarFolha(); break;
    case 'lf-pago': LF.pago = !!v; LF.pagoMexido = true; if ((luzTravada(LF) || horaTravada(LF)) && 'valorOrig' in LF) LF.valor = LF.valorOrig; pintarFolha(); break;
    case 'lf-conta': LF.conta = v; if (!contaDe(v)?.cartao) LF.cartao = false; LF.pagoMexido = LF.id ? LF.pagoMexido : false; pintarFolha(); break;
    case 'lf-cartao': LF.cartao = !!v; if (!LF.id) LF.pagoMexido = false; pintarFolha(); break;
    case 'lf-obs': LF.obsAberta = !LF.obsAberta; pintarFolha(); break;
    case 'lf-ir': ligarIR(LF); delete LF.erros.irDoc; pintarFolha(); break;
    case 'lf-ir-quem': LF.irQuem = v; LF.irOutra = !v; pintarFolha(); if (!v) $('#lf-ir-quem')?.focus(); break;
    case 'lf-racha': ligarRacha(LF); for (const k of ['rxPagou', 'rxCom', 'rxValor']) delete LF.erros[k]; pintarFolha(); break;
    case 'lf-racha-pagou': case 'lf-racha-com': {
      const k = a === 'lf-racha-com' ? 'rxCom' : 'rxPagou';
      LF[k] = v; LF[k + 'Outra'] = !v; delete LF.erros.rxPagou; delete LF.erros.rxCom;
      if (k === 'rxPagou' && v && semAcento(v) === semAcento(LF.rxCom || '')) { const o = pessoasRacha().filter(p => semAcento(p) !== semAcento(v)); LF.rxCom = o.length === 1 ? o[0] : ''; }
      pintarFolha(); if (!v) $(`#${a}`)?.focus();
      break;
    }
    case 'lf-racha-quanto': LF.rxQuanto = v; delete LF.erros.rxValor; pintarFolha(); if (v === 'valor') $('#lf-racha-valor')?.focus(); break;
    case 'lf-racha-volta': LF.rxOk = ''; pintarFolha(); break;
    case 'lf-reemb': case 'lf-reemb-a': case 'lf-reemb-nome': case 'lf-reemb-quanto': case 'lf-reemb-prazo': case 'lf-reemb-abrir': acaoFormReemb(a, v); break;
    case 'reemb-novo': abrirLancamento(null, Object.assign({ tipo: 'despesa' }, REEMB_NOVO)); break;
    case 'reemb-pedi': case 'reemb-pedi-ok': case 'reemb-caiu': case 'reemb-entrada': case 'reemb-conta': case 'reemb-caiu-ok': case 'reemb-nao': acaoReemb(a, id, v); break;
    case 'avista': abrirAVista(); break;
    case 'lf-avista': abrirAVista(LF.valor, +LF.vezes || 0); break;
    case 'gratis': abrirGratis(id); break;
    case 'gratis-cancelei': case 'gratis-fico': resolverGratis(id, a === 'gratis-fico'); break;
    case 'lf-gratis':  // o teste vira um fixo a pagar
      LF.gratisOn = !LF.gratisOn; delete LF.erros.gratisLink;
      if (LF.gratisOn && !LF.id && !repeteFixo(LF)) LF.repete = 'mensal';
      if (LF.gratisOn && !LF.id) Object.assign(LF, { pago: false, pagoMexido: true });
      pintarFolha(); break;
    case 'acerto-ok': acertar(v); break;
    case 'acerto-pix': abrirPix(v); break;
    case 'pix-gerar': gerarPix(); break;
    case 'fin': case 'fin-novo': case 'fin-editar': case 'fin-ok': case 'fin-tipo': case 'fin-juros-em': case 'fin-sac': case 'fin-valor': case 'fin-outro': case 'fin-corta': case 'fin-antecipei': case 'fin-extra':
    case 'fin-extra-corta': case 'fin-extra-ok': case 'fin-extra-apagar': case 'fin-banco': case 'fin-banco-ok': case 'fin-banco-tirar': case 'fin-apagar': acaoFin(a, id, v); break;
    case 'cofre': abrirCofre(id); break;
    case 'cofre-novo': abrirMovCofre(v === 'menos' ? -1 : 1); break;
    case 'cofre-mov': abrirMovCofre(0, id); break;
    case 'cofre-mov-ok': salvarMovCofre(); break;
    case 'cofre-mov-apagar': { const m = FCOF.id, k = COFRE.id;
      persistir(d => { const c = d.cofrinhos.find(x => x.id === k); if (c) c.mov = c.mov.filter(x => x.id !== m); }, 'Apagado', true).then(ok => { if (ok) fecharFolha(false, true); }); break; }
    case 'cofre-quer': abrirQuerCofre(); break;
    case 'cofre-quer-ok': salvarQuerCofre(); break;
    case 'cofre-quer-tirar': salvarQuerCofre(true); break;
    case 'cofre-apagar': { const c = acharCofre(); if (c) confirmar({ titulo: 'Apagar cofrinho?', texto: `Sai o cofrinho de ${emTexto(c.nome)}, com tudo o que entrou e saiu.`, botao: 'Apagar', perigo: true,
      acao: () => persistir(d => { d.cofrinhos = d.cofrinhos.filter(x => x.id !== c.id); }, 'Cofrinho apagado', true) }); break; }
    case 'lf-cod': LF.codAberto = !(LF.codAberto ?? !!LF.codigo); pintarFolha(); break;
    case 'lf-cod-cam': lerComCamera(); break;
    case 'cod-copiar': copiarTexto(v, 'Código copiado. Cole no app do banco.'); break;
    case 'lf-desc-add': addDesconto(+v); break;
    case 'lf-desc-rm': LF.descontos.splice(+v, 1); pintarFolha(); break;
    case 'lf-desc-modo': trocarModoDesc(+el.dataset.i, v); break;
    case 'lf-ler-recibo': lerRecibo(); break;
    case 'desc-abrir': S.ui.descAberto = S.ui.descAberto === v ? null : v; render(); break;
    case 'lf-salvar': salvarLanc(v, !!el.dataset.mais); break;
    case 'lf-duplicar': setLF(Object.assign({}, LF, { id: null, virtual: false, recorrencia: null, competencia: null, grupo: null, parcela: null, compra: '', repete: 'nao', pagoMexido: false, codigo: '', codAberto: undefined, rbPedido: '', rbFim: null, duplicando: true })); pintarFolha(); break;
    case 'lf-excluir': excluirLanc(); break;
    // imagens e IA
    case 'falar': if (!vozPronta()) break; abrirIA(S.ui.tab === 'investimentos' ? 'invest' : 'caixa', 'voz'); break;
    case 'ia-falar': comecarFala(); break;
    case 'fala-mic': if (IAS && IAS.rec === 'on') terminarFala(); else comecarFala(); break;
    case 'chat': if (chatPronto()) abrirChat(); break;
    case 'ch-enviar': if (CH) enviarChat(CH.texto); break;
    case 'ch-sug': if (CH) enviarChat(v); break;
    case 'ch-rapidas': if (CH) { Object.assign(CH, { rapidas: !(CH.rapidas || CH.editando), editando: null, menu: false }); pintarFolha(1e9); } break;
    case 'ch-ed-abrir': if (CH) { Object.assign(CH, { editando: { lista: perguntasChat().slice(), rascunho: '' }, menu: false }); pintarFolha(); } break;
    case 'ch-ed-tirar': if (CH && CH.editando) { CH.editando.lista.splice(+v, 1); pintarFolha(); } break;
    case 'ch-ed-por': if (CH && CH.editando && v && !CH.editando.lista.includes(v)) { CH.editando.lista.push(v); pintarFolha(); } break;
    case 'ch-ed-add': perguntaNova(); break;
    case 'ch-ed-dobra': if (CH && CH.editando) { edDobrar(v); pintarFolha(); } break;
    case 'ch-ed-padrao': if (CH) { guardarPerguntas(null); CH.editando = { lista: perguntasPadrao().slice(), rascunho: '' }; pintarFolha(); } break;
    case 'ch-ed-pronto': if (CH && CH.editando) {
      // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
      const ed = CH.editando, t = (ed.rascunho || '').trim(), lista = ed.lista.map(q => String(q || '').trim()).filter(Boolean).concat(t ? [t] : []);
      guardarPerguntas(lista.join('\n') === perguntasPadrao().join('\n') ? null : lista);  // as da aba: seguem a aba
      CH.editando = null; pintarFolha();
    } break;
    case 'ch-menu': if (CH) { CH.menu = !CH.menu; if (CH.menu) CH.rapidas = false; pintarFolha(1e9); } break;
    case 'ch-camera': anexoDe('camera'); break;
    case 'ch-galeria': anexoDe('galeria'); break;
    case 'ch-arquivo': anexoDe('arquivo'); break;
    case 'ch-mais': if (CH) anexoDe(CH.fonte || 'galeria'); break;
    case 'ch-anexo-rm': if (CH) { CH.anexos.splice(+v, 1); pintarFolha(); } break;
    case 'ch-mic': if (CH && CH.rec === 'on') terminarDitado(); else comecarDitado(); break;
    case 'ch-mic-cancelar': if (CH && CH.rec === 'on') { pararDitado(); Object.assign(CH, { rec: 'off', erro: '' }); pintarFolha(); } break;
    case 'ch-abrir': abrirCaminho(v); break;
    case 'ch-ok': confirmarAcaoChat(id, el.dataset.g); break;
    case 'ch-editar': editarAcaoChat(id, el.dataset.g); break;
    case 'ch-nova':
      if (CH) api.chatLimpar().then(r => { if (CH) { Object.assign(CH, { msgs: r.mensagens || [], erro: '' }); pintarFolha(); } }).catch(e => toast(naoDeu('Não consegui começar uma nova conversa.', e)));
      break;
    case 'fala-ok': terminarFala(); break;
    case 'ia': if (!iaOn()) { toast('A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.'); break; } abrirIA(v); break;
    case 'ia-saldos': if (!iaOn()) { toast('A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.'); break; } abrirIA('invest', null, { saldos: true, pessoa: v || '', sobre: !!el.dataset.sobre }); break;
    case 'ias-pessoa': IAS.pessoa = v; pintarFolha(); break;
    case 'ia-de': {
      if (!iaOn()) break;
      if (MODOS_BEN.includes(v)) { benDe(el.dataset.ini, v); break; }  // O Novo benefício, as milhas e a Nova oportunidade
      const ini = el.dataset.ini, o = { soInvest: v === 'invest', sobre: true };
      if (ini === 'voz' && !vozPronta()) break;
      // a galeria abre direto, sem trocar a janela: se desistir, continua na Nova despesa
      if (ini === 'arquivo') { escolherArquivo('image/*,application/pdf').then(f => { if (!f || !FOLHA) return; abrirIA(v, 'colado', o); iaPegarArquivo(f); }); break; }
      if (ini === 'camera') { abrirCamera(fotos => { abrirIA(v, 'camera', o); iaUsarFotos(fotos); }); break; }
      abrirIA(v, ini, o); break;
    }
    case 'ia-cam': abrirCamera(iaUsarFotos); break;
    case 'cam-fechar': fecharCamera(); break;
    case 'cam-foto': camFoto(); break;
    case 'cam-pronto': camPronto(); break;
    case 'cam-luz': camLuz(); break;
    case 'cam-galeria': camGaleria(); break;
    case 'ia-arq': escolherArquivo('image/*,application/pdf').then(iaPegarArquivo); break;
    case 'ia-arq-rm': IAS.arquivo = null; IAS.pedeSenha = false; IAS.senha = ''; IAS.erro = ''; pintarFolha(); break;
    case 'ias-guardar': IAS.guardarSenha = IAS.guardarSenha === false; pintarFolha(); break;
    case 'senha-nova': abrirSenhaNova(); break;
    case 'senha-salvar': salvarSenhaNova(!!el.dataset.mais); break;
    case 'senha-apagar': api.senhaApagar(v).then(r => { S.senhas = r.senhas; render(); toast('Senha apagada'); }, e => toast(e.message)); break;
    case 'ia-ler': iaLer(); break;
    case 'extrato': abrirExtrato(!!el.dataset.sobre); break;
    case 'ext-arq': escolherArquivo('').then(extratoPegar); break;  // sem filtro: no celular, o OFX ficava apagado na lista
    case 'ia-voltar': IAS.etapa = 'entrada'; pintarFolha(); break;
    case 'ia-marca': { const it = IAS.itens[+el.dataset.i]; it.marcado = !it.marcado; pintarFolha(); break; }
    case 'ia-todos': for (const it of IAS.itens) it.marcado = v ? it.marcado || (!it.desconsiderado && !it.dup) : false; pintarFolha(); break;
    case 'ia-marca-inv': { const it = IAS.invs[+el.dataset.i]; it.marcado = !it.marcado; pintarFolha(); break; }
    case 'ia-salvar': salvarIA(); break;
    case 'ia-outro': salvarIA(true); break;
    case 'ia-fixo': abrirFixoIA(+el.dataset.i); break;
    case 'ia-fixo-usar': usarFixoIA(+el.dataset.i, v); break;
    case 'ia-estava': abrirEstava(+el.dataset.i); break;
    case 'ia-estava-usar': { const it = IAS && IAS.itens[+el.dataset.i]; if (it) it.separado = !v; fecharFolha(false, true); break; }
    case 'iac-conta': IAS.conta = v; if (!contaDe(v)?.cartao) IAS.cartao = false;
      for (const it of IAS.itens) { it.conta = v; it.noCartao = podeCartaoIA(it) && IAS.cartao && !!contaDe(v)?.cartao && it.cartao !== false; }
      pintarFolha(); break;
    case 'iac-cartao': IAS.cartao = !!v; for (const it of IAS.itens) it.noCartao = podeCartaoIA(it) && !!v && !!contaDe(it.conta)?.cartao; pintarFolha(); break;
    case 'iac-banco-novo': // compras no cartão: o banco novo já vem com cartão
      abrirBanco(null, IAS.bancoNovo || '', true);
      if (IAS.cartaoMaioria && FB) { FB.contas[0].cartao = true; FB.contas[0]._aba = 'cartoes'; pintarFolha(); } // abre nos Cartões: falta o dia que fecha e vence
      break;
    case 'iac-sit': IAS.situacao = v; pintarFolha(); break;
    case 'iac-futuras': IAS.futuras = !IAS.futuras; pintarFolha(); break;

    case 'iai-revisar': revisarItemInvest(+el.dataset.i); break;
    case 'iae-liq': IAS.edit.r.liquidez = v; pintarFolha(); break;
    case 'iae-voltar': IAS.edit = null; IAS.etapa = 'revisao'; pintarFolha(); break;
    case 'iae-ok': { const r = IAS.edit.r; if (!(r.valor > 0)) { toast('Coloque o valor.'); break; }
      r.nome = String(r.nome || '').trim() || r.banco || 'Investimento'; r.taxa = Number(String(r.taxa ?? '').replace(',', '.')) || 0;
      IAS.invs[IAS.edit.k] = Object.assign(r, { marcado: true, confianca: 'alta' }); IAS.edit = null; IAS.etapa = 'revisao'; pintarFolha(); break; }
    case 'mem-add':
    case 'mem-del':
      api.memoriaMudar(a === 'mem-add' ? { acao: 'nova', texto: ($('#mem-texto') || {}).value || '' } : { acao: 'apagar', id: el.dataset.v })
        .then(r => { S.mem = r; const field = $('#mem-texto'); if (field && a === 'mem-add') field.value = ''; render(); toast(a === 'mem-add' ? 'A IA vai lembrar' : 'Apagado da memória'); }).catch(e => toast(e.message));
      break;
    case 'falta-de-novo': pedirDeNovo(v); if (FOLHA) pintarFolha(); else render(); break;
    case 'voz-verificar': S.voz = null; carregarVoz(true).then(x => toast(x.pronta ? 'Fala para texto atualizada' : (x.motivo || 'Sem fala para texto'))); render(); break;
    case 'ia-verificar': S.ia = null; carregarVoz(); carregarIA().then(st => toast(st.pronta ? 'IA pronta' : (st.motivo || 'IA não está pronta'))); render(); break;
    case 'f-foto-add':
      escolherArquivo('image/*').then(async file => {
        if (!file) return;
        try { const n = await enviarFoto(file); F.fotos = [...(F.fotos || []), n]; pintarFolha(); } catch (e) { toast(naoDeu('Não consegui enviar a imagem.', e)); }
      });
      break;
    case 'f-foto-rm': F.fotos = (F.fotos || []).filter(n => n !== v); pintarFolha(); break;
    case 'foto-ver': verFoto(v); break;
    case 'inv': abrirInvestimento(id); break;
    case 'olho': S.oculto = !S.oculto; store.set('oculto', S.oculto); render(); break;
    case 'busca-limpar': S.ui.busca = ''; render(); { const q = $('#q'); if (q) q.focus(); } break;
    case 'cx-busca-limpar': S.ui.cxBusca = ''; render(); { const q = $('#cx-q'); if (q) q.focus(); } break;
    case 'ini-busca-limpar': S.ui.agoraBusca = ''; render(); { const q = $('#ini-q'); if (q) q.focus(); } break;
    case 'busca-x': { // O X limpa o campo e a lista volta inteira
      const tudo = v === 'config' && temBusca(v);
      delete BUSCA[v];
      if (tudo) render(); else { const i = $(`#app input[data-busca="${v}"]`); if (i) i.value = ''; aplicarBuscas(); }
      break;
    }
    case 'filtro': S.ui.filtro = v; S.ui.pessoa = null; salvarUI(); render(); break;
    case 'pessoa-f': S.ui.pessoa = v || null; render(); break;
    case 'banco-f': S.ui.banco = v || null; render(); break;
    case 'buscar': irBuscar(); break;
    case 'lado-banco': Object.assign(S.ui, { filtro: 'todos', pessoa: null, banco: v, busca: '' }); irPara('investimentos'); break;
    case 'pessoa': S.ui.filtro = 'terc'; S.ui.pessoa = v; S.ui.banco = null; irPara('investimentos'); break;
    case 'graf-comp': S.invFoco = 'divisao'; Object.assign(S.ui, { gAgrup: v, filtro: 'todos', pessoa: null, banco: null }); salvarUI(); irPara('investimentos'); break;
    case 'g': {
      const k = el.dataset.k;
      if (k === 'gAnos') S.ui.gAnos = +v;
      else if (k === 'gIR') S.ui.gIR = !!v;
      else if (k === 'gSemBens') S.ui.gSemBens = !!v;
      else if (k === 'gSel') S.ui.gSel = S.ui.gSel === v ? null : v;
      else { S.ui[k] = v; if (k === 'gAgrup') S.ui.gSel = null; }
      salvarUI(); render(); break;
    }
    case 'g-venc': // Vencimentos: Por ano (''), Por mês ou ‹ › (o ano), ou tocar numa coluna (sel: marca e desmarca)
      if (el.dataset.k === 'sel') S.ui.gVencSel = S.ui.gVencSel === v ? null : v;
      else { S.ui.gVenc = v; S.ui.gVencSel = null; }
      salvarUI(); render(); break;
    case 'carregar-exemplo': {
      const ex = gerarExemplo();
      persistir(d => { d.bancos = ex.bancos; d.investimentos = ex.investimentos; d.lancamentos = ex.lancamentos; d.recorrencias = ex.recorrencias; d.categorias = ex.categorias; d.exemplo = true; d._hist = ex.historico; }, 'Exemplo carregado');
      break;
    }
    case 'copiar': copiarCampo(v); break;
    case 'apagar-exemplo':
      confirmar({ titulo: 'Apagar exemplo?', texto: 'Os dados de demonstração saem.', botao: 'Apagar exemplo', perigo: true,
        acao: () => persistir(d => { d.bancos = []; d.investimentos = []; d.lancamentos = []; d.recorrencias = []; d.beneficios = []; d.categorias = clone(CATEGORIAS_PADRAO); d.exemplo = false; d._hist = []; }, 'Exemplo apagado') });
      break;
    case 'apagar-tudo':
      confirmar({ titulo: 'Apagar tudo?', texto: `${oQueSai(S.d)} Uma cópia fica em Versões anteriores.`, botao: 'Apagar tudo', perigo: true,
        acao: () => persistir(d => { d.bancos = []; d.investimentos = []; d.lancamentos = []; d.recorrencias = []; d.beneficios = []; d.metas = []; d.horas = []; d.cofrinhos = []; d.financiamentos = []; d.exemplo = false; d._hist = []; d._zerar = true; }, 'Tudo apagado').then(ok => { if (ok) { S.emails = undefined; carregarEmails(); } }) });  // _zerar: o servidor guarda a cópia de antes na hora
      break;
    case 'tema': store.set('tema', v); aplicarTema(); render(); break;  // só neste aparelho
    // escolher uma cor desliga a Cor do dia e fica com ela
    case 'cor': Object.assign(S.d.ajustes, { cor: v, cor_dia: false }); aplicarTema(); render(); persistir(d => { Object.assign(d.ajustes, { cor: v, cor_dia: false }); }); break;
    case 'ajuste': {
      // as chaves vêm ligadas por padrão; as de DESLIGADAS_PADRAO (o aviso no celular), desligadas
      const k = el.dataset.k; const nv = DESLIGADAS_PADRAO.has(k) ? S.d.ajustes[k] !== true : S.d.ajustes[k] === false;
      persistir(d => {
        d.ajustes[k] = nv;
        // Ligou o salário por hora sem fixo: começa com o primeiro recebimento fixo
        if (k === 'hora_on' && nv && !d.recorrencias.some(r => r.id === d.ajustes.hora_fixo && r.tipo === 'receita')) {
          const r = d.recorrencias.find(x => x.tipo === 'receita'); if (r) d.ajustes.hora_fixo = r.id;
        }
      }).then(ok => {
        if (!ok) return;
        FALTA.clear();  // a chave muda o que a tela pede
        if (k === 'ia') { S.ia = null; S.uso = null; S.emails = undefined; carregarVoz(); render(); }
        if (k === 'dicas') carregarDicas();
        if (k === 'oportunidades') { S.oport = undefined; S.promos = undefined; render(); }
        if (k === 'email' || k === 'correria' || k === 'compras' || k === 'openfinance') { S.emails = undefined; carregarEmails(k !== 'correria'); }
        if (k === 'correria') { S.ia = null; carregarVoz(); render(); }  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs; E no Falar
        // ligou o aviso sem ninguém escolhido: começa com quem está usando o app
        const para = { dicas_aviso: 'dicas_para', email_aviso: 'email_para', op_aviso: 'op_para', en_aviso: 'en_para', ben_auto: 'ben_para', hora_aviso: 'hora_aviso_para', conta_aviso: 'conta_aviso_para', inv_aviso: 'inv_aviso_para' }[k];
        if (para && nv && !(S.d.ajustes[para] || []).length) carregarPessoasAviso().then(r => {
          const eu = r && r.pessoas && r.pessoas.find(p => p.eu);
          if (eu && !(S.d.ajustes[para] || []).length) persistir(d => { d.ajustes[para] = [eu.id]; });
        });
        if (k === 'bens') carregarBens();
      });
      break;
    }
    case 'banco': abrirBanco(id); break;
    case 'hora-aviso-dia': {  // Os dias do aviso das horas; fica pelo menos um
      const i = +v, ds = new Set(S.d.ajustes.hora_aviso_dias || [1, 2, 3, 4, 5]);
      if (ds.has(i) && ds.size === 1) { toast('Escolha pelo menos um dia.'); break; }
      if (ds.has(i)) ds.delete(i); else ds.add(i);
      persistir(d => { d.ajustes.hora_aviso_dias = [...ds].sort((x, y) => x - y); }, 'Dias salvos');
      break;
    }
    case 'horas-nova': abrirHoras(null, v || null, !!(FOLHA && [montarVerHoras, montarDiasSemHoras].includes(FOLHA.montar))); break;
    case 'horas-dias': abrirFolha(montarDiasSemHoras); break;
    case 'horas-folga': naoTrabalhei(v ? [v] : diasSemHoras()); break;
    case 'horas-folga-tirar': persistir(d => tirarFolgas(d, [v]), 'Desfeito'); break;
    case 'horas-editar': abrirHoras(id, null, !!(FOLHA && FOLHA.montar === montarVerHoras)); break;
    case 'horas-ver': abrirVerHoras(); break;
    case 'horas-salvar': salvarHoras(!!el.dataset.mais); break;
    case 'horas-apagar': apagarHoras(); break;
    case 'hf-pausa': if (HF) {
      if (el.dataset.k) HF.cadaUn = v; else { HF.outro = v === 'outro'; if (!HF.outro) HF.pausa = +v; }
      HF.erroCada = false; seguirHorario(); pintarFolha();
    } break;
    case 'hv-mes': if (HV) { const n = addYm(HV.ym, +v || 0); if (n <= ymHoje()) { HV.ym = n; pintarFolha(); } } break;
    case 'bens': abrirFolha(montarBens); break;
    case 'bens-atualizar': carregarBens(true); break;
    case 'bens-dir': { const t = taxaBem(el.dataset.k), v = Math.abs(t) * +el.dataset.v; S.bensSign[el.dataset.k] = +el.dataset.v; if (!t) render(); else if (v !== t) salvarTaxaBem(el.dataset.k, v); break; }
    case 'b-sug': {  // Um banco comum no Novo banco
      const o = bancoBrPorNome(v);
      FB.nome = v; FB.erro = '';
      if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' }); else { delete FB.codigo; delete FB.ispb; }
      pintarFolha(); break;
    }
    case 'indice': abrirIndice(v); break;
    case 'indices-auto': api.indices({ auto: !S.d.indices.auto }).then(d => { S.d = normalizar(d); render(); }).catch(e => toast(e.message)); break;
    case 'indices-atualizar':
      markBusy(el, html`${ic('refresh')}Buscando…`);
      api.atualizarIndices().then(d => { S.d = normalizar(d); render(); toast(S.d.indices.erro ? 'Banco Central não respondeu. Mantive os valores.' : 'Índices atualizados'); })
        .catch(e => { toast(naoDeu('Não consegui atualizar.', e)); render(); });
      break;
    case 'relatorio': irPara('mais', null, 'relatorio'); break;
    case 'graficos': irPara('mais', null, 'graficos'); break;  // 1.159.0. A tela do relatório
    case 'rel-det': REL.detalhar = !REL.detalhar; render(); break;
    case 'relgr-horas': REL_GR.horas = !REL_GR.horas; render(); break;
    case 'relgr-ano': REL_GR.ano = v; render(); break;
    case 'relob-mostrar': REL_OB.mostrar = v; render(); break;
    case 'rel-aba': S.ui.relAba = ['ob', 'graficos'].includes(v) ? v : 'patrimonio'; salvarUI(); render(); break;  // Gráficos
    case 'rel-pdf': baixarPdfRelatorio(ev, el); break;
    case 'demo-arq': toast('Na prévia os arquivos não são baixados.'); break;
    case 'backup': api.backup().then(r => { toast(`Backup salvo em ${r.pasta}/${r.arquivo}`); S.backups = null; render(); }).catch(e => toast(naoDeu('Não consegui criar o backup.', e))); break;
    case 'importar': $('#arquivo').click(); break;
    case 'versoes': abrirVersoes(); break;
    case 'tables-refresh': refreshTables(); break;
    case 'dados-entendi': api.dadosEntendi().then(() => { S.d.dados = {}; render(); }).catch(e => toast(e.message)); break;
    case 'rel-de-novo': relDeNovo(); break;
    case 'ver-backups': abrirBackups(); break;
    case 'restaurar':
      confirmar({ titulo: 'Restaurar esta versão?', texto: 'Os dados de agora são trocados por essa versão. Uma cópia de hoje fica guardada.', botao: 'Restaurar',
        acao: () => api.restaurar(v).then(d => { S.d = normalizar(d); render(); toast('Versão restaurada'); }).catch(e => toast(e.message)) });
      break;
    case 'fechar': if (!guardaFolha()) fecharFolha(false, true); break;  // Com mudança, pergunta antes
    case 'folha-voltar': if (!guardaFolha()) fecharFolha(false, true); break;  // O ‹ da janela do CorrerIA, como o X
    case 'sair-ficar': sairDaPergunta(); break;
    case 'sair-nada': break;
    case 'sair-descartar': sairDaPergunta('descartar'); break;
    case 'sair-salvar': sairDaPergunta('salvar'); break;
    case 'confirmar': { const fn = FOLHA && FOLHA.confirmar; fecharFolha(); if (fn) fn(); break; }

    // formulário de investimento
    case 'f-banco': F.banco = v; F.conta = el.dataset.conta || ''; pintarFolha(); break;
    case 'f-set':
      F[el.dataset.k] = v;
      if (el.dataset.k === 'titular' && v === 'terceiros') setTimeout(() => { const i = $('[data-f="terceiro"]'); if (i && !i.value) i.focus(); }, 30);
      pintarFolha(); break;
    case 'f-dividir': F.dividir = !!v; if (v && !F.partes) F.partes = F.valor ? { [F.categoria_bem || 'outros']: F.valor } : {}; pintarFolha(); break;
    case 'f-tipo': {
      F.tipo = v;
      const p = tipoDe(v).p;
      if (!F.id) { F.liquidez = p.liquidez; if (!F.idxEditado) { F.indexador = p.indexador; F.taxa = p.taxa; } }
      // dinheiro e bens têm rendimento próprio; saindo deles, volta o de costume do tipo
      if (v === 'bens' || v === 'dinheiro' || ['deprecia', 'parado'].includes(F.indexador)) Object.assign(F, { indexador: p.indexador, taxa: p.taxa, liquidez: p.liquidez });
      pintarFolha(); break;
    }
    case 'f-idx': {
      if (F.indexador !== v) {
        F.indexador = v; F.idxEditado = true;
        const ix = idxDe(v);
        F.taxa = ix.taxa ? (v === 'cdi_pct' ? 100 : v === 'selic_mais' ? 0 : '') : 0;
        delete F.erros.taxa;
      }
      pintarFolha();
      const t = $('[data-f="taxa"]'); if (t && t.value === '') t.focus();
      break;
    }
    case 'f-obs': F.obsAberta = !F.obsAberta; pintarFolha(); break;
    case 'f-nb': F.novoBanco = F.novoBanco ? null : { nome: '', cor: CORES_BANCO.find(c => ![...S.d.bancos, ...F.bancosNovos].some(b => b.cor === c)) || CORES_BANCO[0] }; pintarFolha(); if (F.novoBanco) $('[data-f="nb-nome"]').focus(); break;
    case 'f-nbcor': F.novoBanco.cor = v; pintarFolha(); break;
    case 'f-nbok': {
      const nome = (F.novoBanco.nome || '').trim();
      if (!nome) { F.erros.nb = 'Dê um nome.'; pintarFolha(); break; }
      const existe = S.d.bancos.find(b => b.nome.toLowerCase() === nome.toLowerCase());
      if (existe) F.banco = existe.id;
      else { const nb = { id: 'b-' + uid(), nome, cor: F.novoBanco.cor }; F.bancosNovos.push(nb); F.banco = nb.id; }
      F.novoBanco = null; delete F.erros.nb; pintarFolha(); break;
    }
    case 'f-fundo': pickFund(+v); break;
    case 'f-fundo-trocar': changeFund(); break;
    case 'f-usar-est': {
      F.valor = Math.round(valorHoje({ valor: F.valor, data_valor: F.data_valor, indexador: F.indexador, taxa: F.taxa }) * 100) / 100;
      F.data_valor = iso(hoje()); pintarFolha(); break;
    }
    case 'f-salvar': salvarInvestimento(!!el.dataset.mais); break;
    case 'f-duplicar':
      setF(Object.assign(F, { id: null, original: null, duplicando: true, nome: F.nome ? F.nome + ' (cópia)' : '' }));
      pintarFolha(); break;
    case 'f-excluir': {
      const alvo = F.id, nome = F.nome;
      confirmar({ titulo: 'Apagar investimento?', texto: html`<b>${nome}</b> sai da lista e dos gráficos. Uma cópia fica em Versões anteriores.`, botao: 'Apagar', perigo: true,
        acao: () => persistir(d => { d.investimentos = d.investimentos.filter(i => i.id !== alvo); }, 'Investimento apagado', true) });
      break;
    }

    // banco
    case 'b-cor': FB.cor = v; pintarFolha(); break;
    case 'b-salvar': salvarBanco(!!el.dataset.mais); break;
    case 'bc-aba': if (FB && FB.contas[+el.dataset.i]) { FB.contas[+el.dataset.i]._aba = v; pintarFolha(); } break;
    case 'ben-novo': abrirBeneficio(null); break;
    case 'lote-faltam': loteComecar({ grupo: v }); break;
    case 'lote-todos': loteComecar({ grupo: v, origens: origensLote(v).map(([o]) => o) }); break;
    case 'lote-parar': api.beneficiosLoteParar().then(loteChegou).catch(e => toast(e.message)); break;
    case 'achado-ver': conferirAchado(v); break;
    case 'achado-tirar': tirarAchado(v); break;
    case 'ben-editar': abrirBeneficio(id, !!el.closest('#folhas')); break;
    case 'ben-usar': usarBeneficio(id); break;
    case 'ben-identificar': abrirLerBeneficios(v, true, '', true); break;
    case 'ben-ver': abrirVerBeneficios(v); break;
    case 'meta-nova': abrirMeta(null); break;
    case 'meta-editar': abrirMeta(id); break;
    case 'fmeta-seg': if (FMETA) {
      FMETA[el.dataset.k] = v; FMETA.erro = '';
      // Investindo e Gastando são da conta: a conta fica; o Outro plano é de um fixo
      if (el.dataset.k === 'tipo' && !FMETA.origem.startsWith(v === 'plano' ? 'fixo:' : 'conta:')) FMETA.origem = '';
      origemMeta(FMETA.origem); pintarFolha();
    } break;
    case 'fmeta-origem': if (FMETA) { origemMeta(v); pintarFolha(); } break;
    case 'fmeta-cartao': if (FMETA) {
      const c = contaDe(FMETA.origem.slice(6)), q = cartoesMeta(FMETA, c), n = v === 'nenhum' ? [] : q.includes(v) ? q.filter(x => x !== v) : q.concat(v);
      FMETA.cartoes = CARTOES_META.filter(x => n.includes(x)); pintarFolha();
    } break;
    case 'origem-modo': { const f = formOrigem(el.dataset.f); if (f) { f.origemModo = v; if (!v || !String(f.origem || '').startsWith(v + ':')) f.origem = ''; pintarFolha(); } break; }
    case 'fmeta-salvar': salvarMeta(!!el.dataset.mais); break;
    case 'fmeta-excluir': { const f = FMETA; confirmar({ titulo: 'Apagar oportunidade?', texto: `${emTexto(f.ganha)} sai da lista.`, botao: 'Apagar', perigo: true,
      acao: () => persistir(d => { d.metas = d.metas.filter(x => x.id !== f.id); }, 'Oportunidade apagada', true) }); break; }
    case 'bler-meta': if (BLER && BLER.metas[+v]) { BLER.metas[+v].on = !BLER.metas[+v].on; pintarFolha(); } break;
    case 'bler-prox': if (BLER && BLER.proximo) { BLER.proximo.on = !BLER.proximo.on; pintarFolha(); } break;
    case 'bler-arq': escolherArquivo('image/*,application/pdf').then(blerPegarArquivo); break;
    case 'bler-cam': abrirCamera(blerFotos); break;
    case 'bler-arq-rm': if (BLER) { BLER.arquivo = null; BLER.erro = ''; pintarFolha(); } break;
    case 'bler-ler': blerLer(); break;
    case 'bler-marca': if (BLER && BLER.itens[+v]) { BLER.itens[+v].on = !BLER.itens[+v].on; pintarFolha(); } break;
    case 'bler-voltar': if (BLER) { BLER.etapa = 'entrada'; BLER.erro = ''; pintarFolha(); } break;
    case 'bler-salvar': salvarLerBeneficios(); break;
    case 'bler-outro': salvarLerBeneficios(true); break;
    case 'fben-origem': if (FBEN) { FBEN.origem = v; FBEN.origemModo = null; pintarFolha(); } break;
    case 'fben-cartao': if (FBEN) {
      const c = contaBen(FBEN), q = cartoesMeta(FBEN, c), n = v === 'nenhum' ? [] : q.includes(v) ? q.filter(x => x !== v) : q.concat(v);
      FBEN.cartoes = CARTOES_META.filter(x => n.includes(x)); pintarFolha();
    } break;
    case 'bler-origem': if (BLER) { BLER.origem = v; BLER.origemModo = null; pintarFolha(); } break;
    case 'fben-seg': if (FBEN) { FBEN[el.dataset.k] = v; FBEN.erro = ''; if (el.dataset.k === 'tipo' && v === 'milhas' && FBEN.prox_unidade == null) soltarMilhas(FBEN); pintarFolha(); } break;
    case 'fmil-lote-rm': if (FBEN) { FBEN.vencem_mais = (FBEN.vencem_mais || []).filter((_, k) => k !== +v); pintarFolha(); } break;
    case 'fben-salvar': salvarBeneficio(!!el.dataset.mais); break;
    case 'fben-explicar': explicarBeneficio(); break;
    case 'fben-uso-rm': if (FBEN) { FBEN.usos = (FBEN.usos || []).filter(u => u.id !== v); pintarFolha(); } break;
    case 'fben-usou': if (FBEN && FBEN.lancar) { const q = Math.round((numDinheiro(FBEN.valor) || 0) * 100) / 100; if (!(q > 0)) { toast('Diga quanto usou.'); break; } const f = FBEN.lancar; fecharFolha(false, true); f(q); } break;
    case 'fben-excluir': { const f = FBEN, mil = ehMilhas(f); confirmar({ titulo: mil ? 'Apagar milhas?' : 'Apagar benefício?', texto: `${emTexto(mil ? nomeMilhas(f) : f.nome)} sai da lista, com os ${mil ? 'resgates' : 'usos'}.`, botao: 'Apagar', perigo: true,
      acao: () => persistir(d => { d.beneficios = d.beneficios.filter(x => x.id !== f.id); }, mil ? 'Milhas apagadas' : 'Benefício apagado', true) }); break; }
    case 'bc-add': FB.contas.push({ id: 'k-' + uid(), pessoa: '', cartao: false, fechamento: '', vencimento: '' }); pintarFolha(); break;
    case 'bc-rm': FB.contas.splice(+el.dataset.i, 1); pintarFolha(); break;
    case 'bc-cartao': { const c = FB.contas[+el.dataset.i]; c.cartao = !c.cartao; pintarFolha(); break; }
    case 'bc-global': { const c = FB.contas[+el.dataset.i], k = el.dataset.k; if (c[k]) delete c[k]; else c[k] = 'USD'; pintarFolha(); break; }
    case 'bc-moeda': { FB.contas[+el.dataset.i][el.dataset.k] = v; pintarFolha(); break; }
    case 'bc-global-adic': { const c = FB.contas[+el.dataset.i], k = el.dataset.k || 'credito_global_adicional'; c[k] = !c[k]; pintarFolha(); break; }
    case 'bc-debito': { const c = FB.contas[+el.dataset.i]; if (c.debito === false) delete c.debito; else c.debito = false; pintarFolha(); break; }
    case 'bc-adic': { const c = FB.contas[+el.dataset.i]; c.adicionais = (c.adicionais || []).length ? [] : [{ id: 'a-' + uid(), pessoa: '', limite: '' }]; pintarFolha(); break; }
    case 'bc-nivel': {
      const k = el.dataset.k, i = el.dataset.i, c = FB && FB.contas[+i];
      if (!c) break;
      if (el.dataset.v === '__outro') {
        // Outro: o campo vira texto, para escrever o nível
        c._outro = Object.assign({}, c._outro, { [k]: true });
        c[k] = '';
        pintarFolha();
        setTimeout(() => { const t = $(`[data-fbc="${k}"][data-i="${i}"]`); if (t) t.focus(); }, 60);
        break;
      }
      c[k] = el.dataset.v;
      pintarFolha();
      break;
    }
    case 'bc-adic-add': { const c = FB.contas[+el.dataset.i]; (c.adicionais = c.adicionais || []).push({ id: 'a-' + uid(), pessoa: '', limite: '' }); pintarFolha(); break; }
    case 'bc-adic-rm': { const c = FB.contas[+el.dataset.i]; c.adicionais.splice(+el.dataset.j, 1); pintarFolha(); break; }
    case 'bc-adic-mesmo': { const a = FB.contas[+el.dataset.i].adicionais[+el.dataset.j]; a.mesmo_limite = !a.mesmo_limite; pintarFolha(); break; }
    case 'b-excluir': {
      // A janela conta tudo o que fica sem banco, e a compra do cartão fica no vencimento da fatura dela (sem o cartão, valeria o dia da compra: a
      // fatura aberta virava contas atrasadas e a paga mudava de mês no Caixa)
      const alvo = FB.id, ks = new Set((S.d.bancos.find(b => b.id === alvo)?.contas || []).map(c => c.id)), doBanco = l => !l.pulado && ks.has(l.conta);
      const ls = S.d.lancamentos.filter(doBanco), compras = new Map(ls.filter(l => l.cartao).map(l => [l.id, dataCaixa(l)]));
      // e o fixo que já caiu numa fatura (a compra dele não está lançada) vira a conta do vencimento dela
      const doFixo = lancamentosEntre(addYm(compHoje(), -2), addYm(compHoje(), 3)).filter(l => l.virtual && l.cartao && ks.has(l.conta) && l.data <= iso(hoje()) && l.dc !== l.data);
      const ns = [S.d.investimentos.filter(i => i.banco === alvo).length, ls.length, S.d.recorrencias.filter(doBanco).length];
      const o = [['investimento', 'investimentos'], ['lançamento', 'lançamentos'], ['fixo', 'fixos']].map((x, k) => ns[k] && plural(ns[k], ...x)).filter(Boolean);
      confirmar({ titulo: 'Apagar banco?', texto: o.length ? `${juntarE(o)} ${ns.reduce((a, b) => a + b, 0) === 1 ? 'fica' : 'ficam'} sem banco. Dá para escolher outro depois.${doFixo.length || ls.some(l => l.cartao && !l.pago) ? ' As compras da fatura aberta viram contas a pagar no vencimento dela.' : ''}` : 'O banco sai da lista.', botao: 'Apagar', perigo: true,
        acao: () => persistir(d => {
          d.bancos = d.bancos.filter(b => b.id !== alvo);
          d.investimentos.forEach(i => { if (i.banco === alvo) i.banco = ''; });
          for (const l of doFixo) {
            if (d.lancamentos.some(x => x.recorrencia === l.recorrencia && x.competencia === l.competencia)) continue;
            const x = materializar(l);
            compras.set(x.id, l.dc);
            d.lancamentos.push(x);
          }
          for (const l of d.lancamentos) {
            const v = ks.has(l.conta) && compras.get(l.id);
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
      api.indices({ [v]: val }).then(d => { S.d = normalizar(d); fecharFolha(); render(); toast('Índice atualizado'); }).catch(e => toast(e.message));
      break;
    }
    default: break;
  }
});
