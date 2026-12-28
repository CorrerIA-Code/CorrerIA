/* Salvar as mudanças: juntar com o que outra pessoa mudou, a fila e o Desfazer. */
import { apiDemo } from "../api/demo.js";
import { apiServidor, naoDeu } from "../api/server.js";
import { pintarLado, pintarNav } from "../components/nav.js";
import { FOLHA, pintarFolha } from "../components/sheet.js";
import { clone, uid } from "../helpers/format.js";
import { aplicarHoras } from "../screens/salary-hours.js";
import { agendarDicas } from "../screens/saving-tips.js";
import { toast } from "../shared/toast.js";
import { DEMO } from "./constants.js";
import { render } from "./render.js";
import { JAN } from "./start.js";
import { S, normalizar } from "./state.js";

export const api = DEMO ? apiDemo() : apiServidor;

export let fila = Promise.resolve();
/* Desfazer um Apagar: o que a ação tirou volta para o mesmo lugar, o que ela mudou volta como era e o que ela criou
   (a linha que pula um mês de um fixo) sai. O que outro aparelho mudou depois fica. */
export const LISTAS_DESFAZER = ['lancamentos', 'recorrencias', 'investimentos', 'bancos', 'beneficios', 'metas', 'categorias', 'horas', 'cofrinhos', 'financiamentos'];
const fotografia = d => Object.fromEntries(LISTAS_DESFAZER.map(k => [k, clone(d[k] || [])]));
function desfazerPara(d, antes, depois) {
  const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  for (const k of LISTAS_DESFAZER) {
    const porId = l => new Map(l.filter(x => x && x.id != null).map(x => [x.id, x]));
    const A = porId(antes[k]), D = porId(depois[k]);
    d[k] = (d[k] || []).filter(x => !(x && x.id != null && D.has(x.id) && !A.has(x.id) && igual(x, D.get(x.id))));
    antes[k].forEach((x, i) => {
      if (!x || x.id == null) return;
      const j = d[k].findIndex(y => y.id === x.id);
      if (j < 0) { if (!D.has(x.id)) d[k].splice(Math.min(i, d[k].length), 0, clone(x)); }
      else if (!igual(x, D.get(x.id)) && igual(d[k][j], D.get(x.id))) d[k][j] = clone(x);
    });
  }
}

/* Outro aparelho gravou enquanto a pessoa preenchia. A mudança dela é refeita sobre os dados de lá (refeito) e, no que ela não mudou aqui (meu igual
   ao antes), fica o do outro: a janela de editar grava o cadastro inteiro, como estava ao abrir. No mesmo campo, vale o de quem salvou por último;
   uma soma (o Aplicar mais) soma nos dois. */
const CAMPOS_DADOS = ['bancos', 'investimentos', 'ajustes', 'exemplo', 'lancamentos', 'recorrencias', 'categorias', 'beneficios', 'metas', 'horas', 'cofrinhos', 'financiamentos'];
const mesmoDado = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const comCampos = x => !!x && typeof x === 'object' && !Array.isArray(x);
const comIds = l => Array.isArray(l) && l.every(x => comCampos(x) && x.id != null);
const porId = l => new Map(l.map(x => [x.id, x]));
function juntarDado(antes, meu, dele, refeito, topo) {
  const q = [antes, meu, dele, refeito];
  if (q.every(comIds)) {
    const [A, M, D, R] = q.map(porId);
    // o que o outro tirou de dentro do que a janela gravou inteiro (uma conta do banco), sem mudança daqui, continua fora
    const saiu = x => !topo && !D.has(x.id) && A.has(x.id) && M.has(x.id) && mesmoDado(A.get(x.id), M.get(x.id));
    const out = refeito.filter(x => !saiu(x)).map(x => A.has(x.id) && M.has(x.id) && D.has(x.id) ? juntarDado(A.get(x.id), M.get(x.id), D.get(x.id), x) : x);
    // e o que ele criou lá dentro (mais uma conta no mesmo banco) continua
    if (!topo) out.push(...dele.filter(x => !A.has(x.id) && !R.has(x.id)));
    // o outro apagou justamente o que a pessoa acabou de mudar: volta, com a mudança
    const mudei = meu.filter(x => A.has(x.id) && !mesmoDado(A.get(x.id), x));
    if (mudei.length === 1 && !D.has(mudei[0].id) && !R.has(mudei[0].id)) out.splice(Math.min(meu.indexOf(mudei[0]), out.length), 0, mudei[0]);
    return out;
  }
  if (mesmoDado(refeito, dele)) return dele;
  if (q.every(comCampos)) {
    const out = {};
    for (const k of new Set([...Object.keys(dele), ...Object.keys(refeito)])) {
      const v = juntarDado(antes[k], meu[k], dele[k], refeito[k]);
      if (v !== undefined) out[k] = v;
    }
    return out;
  }
  return mesmoDado(antes, meu) || (typeof meu !== 'number' && mesmoDado(meu, dele)) ? dele : refeito;
}
function juntarMudanca(antes, meu, dele, refeito) {
  if (refeito._zerar || refeito._hist) return refeito;
  // o mesmo fixo do mesmo mês lançado nos dois aparelhos (os dois tocaram em Paguei): fica um só
  const D = porId(dele.lancamentos), doMes = x => x.recorrencia && x.competencia ? x.recorrencia + '|' + x.competencia : '';
  const la = new Map(dele.lancamentos.filter(doMes).map(x => [doMes(x), x.id]));
  for (const x of refeito.lancamentos.filter(x => !D.has(x.id) && la.has(doMes(x)))) {
    const id = la.get(doMes(x));
    refeito.lancamentos = refeito.lancamentos.filter(y => y !== x).map(y => y.id === id ? Object.assign({}, y, x, { id }) : y);
  }
  for (const k of CAMPOS_DADOS) refeito[k] = juntarDado(antes[k], meu[k], dele[k], refeito[k], true);
  return refeito;
}

/* A gravação que ficou sem resposta (a rede do celular caiu depois de o servidor gravar). A pessoa lê «Tente de novo» e toca de novo: sem isto, a
   despesa entrava duas vezes e a transferência saía em dobro. Cada gravação leva um número (pedido), e o servidor guarda os dos últimos; antes da
   seguinte, a tela pergunta se o que ficou sem resposta está lá. Está e é a mesma mudança: é ela, e nada é gravado de novo. Está e é outra: a tela
   mostra a de antes, e a pessoa confere. */
let PERDIDO = null;  // {id, antes, depois, folha}
const MUDOU_LA = 'Os dados mudaram em outro aparelho. Confira e tente de novo.', ANTES_SALVA = 'A mudança de antes foi salva. Confira e tente de novo.';
// dentro de um mut: a mudança não cabe nos dados de agora (o outro aparelho já fez, ou tirou o que ela mudava). A frase vai no aviso;
// com fecha, a janela fecha; sem, ela continua, desenhada com os dados de agora
export const INV_SUMIU = 'Esse investimento foi apagado em outro aparelho.';
export const recusar = (frase = MUDOU_LA, fecha = false) => { throw Object.assign(new Error(frase), { recusa: true, fecha }); };
function mesmaMudanca(antes, a, b) {  // os ids novos e a hora do relógio mudam a cada vez: não contam
  const texto = d => JSON.stringify(CAMPOS_DADOS.map(k => d[k] ?? null)), velho = texto(antes);
  const sem = d => {
    let t = texto(d).replace(/"\d{4}-\d\d-\d\dT\d\d:\d\d[^"]*"/g, '"agora"');
    const novos = [...new Set([...t.matchAll(/"(?:id|grupo)":"([^"]+)"/g)].map(m => m[1]))].filter(x => !velho.includes(`"${x}"`));
    novos.forEach((x, n) => { t = t.split(x).join('novo ' + n); });
    return t;
  };
  return sem(a) === sem(b);
}
/* Grava a mudança (mut) e mostra ok. Com desfazer, o aviso ganha o Desfazer (para os Apagar): true volta as listas como estavam; uma função é a
   mudança contrária. calado: o que o app grava sozinho não avisa nada, nem o erro, e só mexe no número do Agora. O mut pode rodar mais de uma vez
   (outro aparelho gravou antes): o que ele soma sai dos dados que recebe, e não de uma conta feita fora dele, e o recusar dele para tudo. */
export function persistir(mut, ok, desfazer, calado = false) {
  fila = fila.catch(() => {}).then(async () => {
    const mudar = d => { const n = clone(d); mut(n); if (!n._zerar) aplicarHoras(n); return n; };  // As horas no salário (o servidor faz o mesmo ao gravar)
    const parar = (frase, dele, fecha = false) => {
      if (dele) { S.d = dele; render(); if (FOLHA && !fecha && !calado) pintarFolha(); }
      if (!calado) toast(frase);
      return fecha;
    };
    const vista = S.d;
    let base = vista, novo, salvo, perdido = calado ? null : PERDIDO;
    // a gravação sem resposta está nos dados do servidor? 'feita': é esta mesma mudança; 'outra': a pessoa confere antes
    const achar = dele => {
      const p = perdido;
      if (!p || !dele.pedidos.includes(p.id)) return '';
      const vi = vista.pedidos.includes(p.id);  // a tela já mostrava a de antes: noutra janela, é uma mudança nova
      PERDIDO = perdido = null;
      if (vi && p.folha !== FOLHA) return '';
      try { if (mesmaMudanca(p.antes, mudar(p.antes), p.depois)) { base = p.antes; salvo = dele; return 'feita'; } } catch { /* não cabe nos dados de antes: é outra */ }
      return vi ? '' : 'outra';
    };
    if (perdido) {
      let dele;
      try { dele = normalizar(await api.state()); } catch (e) { return parar(naoDeu('Não consegui salvar.', e)); }
      if (achar(dele) === 'outra') return parar(ANTES_SALVA, dele);
    }
    if (!salvo) try { novo = mudar(base); } catch (e) { if (!e.recusa) throw e; return parar(e.message, null, e.fecha); }
    for (let vez = 1; !salvo; vez++) {
      const id = uid(), corpo = { rev: base.rev, pedido: id };
      for (const k of CAMPOS_DADOS) corpo[k] = novo[k];
      if (novo._hist) { corpo.substituir_historico = true; corpo.historico = novo._hist; }
      if (novo._zerar) corpo.zerar = true;  // Começar do zero: uma cópia em Versões anteriores antes, sem esperar os 10 minutos
      try { salvo = await api.save(corpo); }
      catch (e) {
        if (!e.conflito) {
          if (!calado) PERDIDO = { id, antes: clone(base), depois: clone(novo), folha: FOLHA };
          return parar(naoDeu('Não consegui salvar.', e));
        }
        const dele = normalizar(e.d), qual = achar(dele);
        if (qual === 'feita') break;
        if (qual === 'outra') return parar(ANTES_SALVA, dele);
        const antes = base, meu = novo;
        base = S.d = dele;
        try { novo = vez < 4 && juntarMudanca(antes, meu, base, mudar(base)); }
        catch (e2) { if (e2.recusa) return parar(e2.message, base, e2.fecha); novo = null; }
        if (!novo) return parar(MUDOU_LA, base);
        if (!novo._zerar) aplicarHoras(novo);
      }
    }
    if (!calado) PERDIDO = null;
    // a resposta perdida: só há Desfazer se ninguém gravou depois dela
    const foto = desfazer === true && (novo || salvo.rev === base.rev + 1) ? fotografia(base) : null;
    S.d = normalizar(salvo);
    if (calado && base === vista) { pintarNav(); pintarLado(); return true; }
    if (JAN.aberta) JAN.salvou = true;  // A janela do CorrerIA avisa salvo ao fechar
    render();
    if (ok && foto) {
      const depois = fotografia(S.d);
      toast(ok, { rotulo: 'Desfazer', fazer: () => persistir(d => desfazerPara(d, foto, depois), 'Desfeito') });
    } else if (ok) toast(typeof ok === 'function' ? ok() : ok, typeof desfazer === 'function' ? { rotulo: 'Desfazer', fazer: () => persistir(desfazer, 'Desfeito') } : null);
    agendarDicas();
    return true;
  });
  return fila;
}
