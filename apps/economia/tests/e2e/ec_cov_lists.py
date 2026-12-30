# A cobertura da tela: os caminhos das listas prontas, do histórico, dos similares e do Selecionar que o ec_lists, o ec_select e o ec_list não
# passam: o Começar de novo, o Mover itens (marcar e desmarcar todos, um item, o destino), o Editar com e sem ícone, o nome repetido, a lista sem
# letras no nome, a 20ª lista, apagar a última com o Roteiro em Nenhuma; o histórico com mais de 99, a procura nele e o item que não entra; os
# similares (sem a busca direta, buscando, em litro e metro, da busca de antes); o Comparar sem a IA e o Selecionar (Alterar sem mudar nada, mudar o
# setor, pôr em outra lista e tirar de uma lista). Pelo window.ECO_T (inside.py); listas, itens e valores inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20, "merc-verde": 22}, "base": {"quantidade": 5, "unidade": "kg"}},
              {"produto": "Café de Exemplo", "precos": {"merc-azul": 15}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "opcoes": {"listas": True},
       "listas": [{"id": "semanal", "nome": "Compra semanal", "comprados": ["arroz de exemplo"]}, {"id": "mensal", "nome": "Compra mensal"}],
       "lista": [{"produto": "Arroz de Exemplo", "listas": ["semanal"]}, {"produto": "Café de Exemplo", "listas": ["semanal", "mensal"]},
                 {"produto": "Feijão de Exemplo", "listas": ["mensal"]}]}

# toca no botão (pelo seletor, dentro do #listasWrap) e devolve o aviso que apareceu (ou "")
TOUCHES = """() => { window.toca = async (sel, raiz = '#listasWrap', avisa = false) => {
  const t = document.getElementById('toast'); await quieto(); t.hidden = true; t.textContent = '';
  const b = document.querySelector(raiz + ' ' + sel) || document.querySelector('#window-body ' + sel); if (!b) return 'sem ' + sel;  // 1.107.0: ou na janela
  b.click(); await dorme(120); await quieto();
  for (let i = 0; avisa && i < 19 && (t.hidden || !t.textContent.trim()); i++) await dorme(100);  // 1.144.0: como no envia()
  return t.hidden ? '' : t.textContent.trim(); };
  window.envia = async (nome) => { const t = document.getElementById('toast'); await quieto(); t.hidden = true; t.textContent = '';
    document.getElementById('list-name').value = nome; document.getElementById('list-form').requestSubmit(); await dorme(120); await quieto();
    // 1.138.0: com a máquina ocupada, o aviso pode chegar depois dos 120 ms: espera até 2 s por ele
    for (let i = 0; i < 19 && (t.hidden || !t.textContent.trim()); i++) await dorme(100);
    return t.hidden ? '' : t.textContent.trim(); };
  return true; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(TOUCHES)

            # -- a semanal aberta: o Começar de novo
            r = await pg.evaluate("""async () => { await toca('[data-la="semanal"]'); const tem = !!document.querySelector('[data-lrecomecar]');
              return [tem, await toca('[data-lrecomecar]'), ECO_T.state.listas[0].comprados.length]; }""")
            check(r == [True, "Compra semanal: pronta para a próxima compra", 0], f"o Começar de novo ({r})")
            r = await pg.evaluate("""async () => { const T = ECO_T; T.LIST_ED = null; T.renderLists();
              const b = document.createElement('button'); b.dataset.lrecomecar = 'nao-existe'; document.getElementById('lists-extra').appendChild(b);
              return toca('[data-lrecomecar="nao-existe"]'); }""")
            check(r == "", f"o Começar de novo de uma lista que não existe ({r})")

            # -- Mover itens: um destino só (já escolhido), marcar todos, desmarcar, um item, mover
            r = await pg.evaluate("""async () => { const T = ECO_T, txt = (s) => (document.querySelector('#listasWrap ' + s) || document.querySelector('#window-body ' + s) || {}).textContent;
              await toca('[data-lmover]'); const r = [T.LIST_ED.alvo, txt('[data-lmok]'), document.querySelector('[data-lmok]').disabled];
              await toca('[data-lmtodos]'); r.push(txt('[data-lmok]'), txt('[data-lmtodos]'));
              await toca('[data-lmtodos]'); r.push(txt('[data-lmok]'));
              const c = document.querySelector('[data-lmit="arroz de exemplo"]'); c.checked = true; c.dispatchEvent(new Event('change', {bubbles: true})); await dorme(50);
              r.push(txt('[data-lmok]'));
              await toca('[data-lmalvo="mensal"]'); r.push(T.LIST_ED.alvo);
              r.push(await toca('[data-lmok]'), JSON.stringify(T.state.lista[0].listas));
              return r; }""")
            check(r == ["mensal", "Mover", True, "Mover 2 itens", "Todos", "Mover", "Mover 1 item", "mensal",
                        '"Arroz de Exemplo" foi para Compra mensal', '["mensal"]'], f"o Mover itens ({r})")
            # mover sem destino: o item fica sem lista
            r = await pg.evaluate("""async () => { const T = ECO_T; T.ui.listaAtual = 'mensal'; T.LIST_ED = {mover: 'mensal', alvo: '', sel: {'feijao de exemplo': true}};
              T.renderLists(); document.querySelector('[data-lmok]').disabled = false;
              const m = await toca('[data-lmok]'); return [m, T.state.lista[2].listas === undefined]; }""")
            check(r[1] is True, f"sem destino, o item fica sem lista ({r})")

            # -- Editar: o ícone (tocar de novo tira), o nome vazio, o nome repetido, salvar sem ícone
            r = await pg.evaluate("""async () => { const T = ECO_T; T.ui.listaAtual = 'semanal'; T.LIST_ED = null; T.renderList();
              await toca('[data-lren="semanal"]'); const ic = document.querySelector('[data-lic]').dataset.lic;
              await toca('[data-lic="' + ic + '"]'); const a = T.LIST_ED.icone; await toca('[data-lic="' + ic + '"]'); const b = T.LIST_ED.icone;
              const vazio = await envia('   '), inval = document.getElementById('list-name').getAttribute('aria-invalid');
              const rep = await envia('compra mensal'), ok = await envia('Compra da semana');
              return [a === ic, b, vazio, inval, rep, ok, T.state.listas[0].nome, 'icone' in T.state.listas[0]]; }""")
            check(r == [True, "", "", "true", "Já tem uma lista compra mensal.", "Lista salva", "Compra da semana", False], f"o Editar ({r})")
            # o Editar de uma lista com ícone começa com ele; salvar com ele
            r = await pg.evaluate("""async () => { const T = ECO_T; T.state.listas[0].icone = '🛒'; T.LIST_ED = {renomear: 'semanal'}; T.renderLists();
              const ic = T.LIST_ED.icone, m = await envia('Compra da semana'); return [ic, m, T.state.listas[0].icone]; }""")
            check(r == ["🛒", "Lista salva", "🛒"], f"o Editar com o ícone ({r})")
            # outro formulário dentro das listas não conta; o X da janela fecha (sem o Cancelar)
            r = await pg.evaluate("""async () => { const T = ECO_T, f = document.createElement('form'); f.id = 'outro'; document.getElementById('lists-extra').appendChild(f);
              f.addEventListener('submit', (e) => e.preventDefault()); f.requestSubmit(); await dorme(50);
              T.LIST_ED = {novo: true}; T.renderLists(); const lx = document.querySelectorAll('#window-body [data-lx]').length;
              document.getElementById('window-x').click(); await dorme(120); return [lx, T.LIST_ED, document.getElementById('window').hidden]; }""")
            check(r == [0, None, True], f"o X fecha a Nova lista ({r})")
            # Os campos da janela fecham pelo título (o aparelho lembra) e o Adicionar e abrir outro deixa a janela aberta, limpa
            r = await pg.evaluate("""async () => { const T = ECO_T; await toca('[data-lnova]'); const t = document.querySelector('#window-body [data-ldobra="icone"]');
              t.click(); const a = [t.parentNode.classList.contains('is-closed'), t.getAttribute('aria-expanded'), T.ui.listaFech.indexOf('icone') >= 0];
              t.click(); a.push(T.ui.listaFech.indexOf('icone') >= 0);
              document.getElementById('list-name').value = 'Feira'; document.querySelector('#list-form [data-loutro]').click(); await dorme(150); await quieto();
              a.push(document.getElementById('toast').textContent.trim(), !document.getElementById('window').hidden, document.getElementById('list-name').value, !!(T.LIST_ED && T.LIST_ED.novo),
                     T.state.listas.some((l) => l.nome === 'Feira'));
              document.getElementById('window-x').click(); await dorme(120); return a; }""")
            check(r == [True, "false", True, False, "Adicionado. Pode adicionar o próximo.", True, "", True, True], f"os campos que fecham e o Adicionar e abrir outro ({r})")
            # a lista nova com um nome sem letras: o id «lista-…»
            r = await pg.evaluate("""async () => { const T = ECO_T; await toca('[data-lnova]'); return document.querySelector('#list-form .btn[type=submit]').textContent.trim(); }""")
            check(r == "Adicionar", f"a lista nova com o Adicionar (1.87.3) ({r})")
            r = await pg.evaluate("""async () => { const T = ECO_T; const m = await envia('!!!');
              const l = T.state.listas[T.state.listas.length - 1]; return [m, l.id.indexOf('lista-') === 0, T.ui.listaAtual === l.id]; }""")
            check(r == ["Lista !!! criada", True, True], f"a lista sem letras no nome ({r})")
            # o submit sem o LIST_ED (a janela foi desenhada de novo)
            r = await pg.evaluate("""async () => { const T = ECO_T; T.LIST_ED = {novo: true}; T.renderLists(); T.LIST_ED = null;
              return envia('Compra do mês'); }""")
            check(r == "Lista Compra do mês criada", f"o Criar sem o estado do formulário ({r})")

            # -- 40 listas: a Nova lista continua ali
            r = await pg.evaluate("""() => { const T = ECO_T, ls = T.state.listas; T.state.listas = Array.from({length: 40}, (_, i) => ({id: 'l' + i, nome: 'Lista ' + i}));
              T.LIST_ED = null; T.renderLists(); const r = !!document.querySelector('[data-lnova]'); T.state.listas = ls; T.renderLists(); return r; }""")
            check(r is True, "com 40 listas, ainda dá para criar outra")

            # -- 1.132.0: a última lista não se apaga (sempre há uma padrão): sem o Apagar lista, e o da janela de antes avisa
            r = await pg.evaluate("""async () => { const T = ECO_T; T.state.listas = [{id: 'unica', nome: 'Única'}]; T.state.lista.forEach((it) => { it.listas = ['unica']; });
              T.ui.listaAtual = 'unica'; T.state.roteiro.listas = [T.NONE_OF_THEM, 'unica']; T.LIST_ED = null; T.renderList();
              const sem = await toca('[data-ldel="unica"]'); T.LIST_ED = {apagar: 'unica'}; T.renderLists(); const m = await toca('[data-lapagar="unica"]');
              return [sem, m, T.state.listas.length, T.ui.listaAtual, T.state.lista.every((it) => it.listas && it.listas[0] === 'unica')]; }""")
            check(r == ['sem [data-ldel="unica"]', "Sempre precisa haver uma lista padrão.", 1, "unica", True], f"a última lista fica ({r})")

            # -- o histórico: mais de 99, a procura e o item que não entra
            r = await pg.evaluate("""async () => { const T = ECO_T, h0 = T.state.historico;
              T.state.historico = Array.from({length: 120}, (_, i) => ({produto: 'Item ' + i, compras: i % 2 ? ['2026-10-0' + (i % 9 + 1)] : [], saiu: '2026-10-01'}));
              T.state.historico[1].compras = ['2026-10-01', '2026-10-02'];
              T.HIST_OPEN = true; T.renderHist(); const r = [document.getElementById('histN').textContent];
              const ni = document.getElementById('new-item');
              ni.value = 'Item 11'; ni.dispatchEvent(new Event('input', {bubbles: true})); await dorme(50); r.push(document.getElementById('histMeta').textContent);
              ni.value = 'zzz'; ni.dispatchEvent(new Event('input', {bubbles: true})); await dorme(50); r.push(document.getElementById('histMeta').textContent);
              ni.value = ''; ni.dispatchEvent(new Event('input', {bubbles: true})); await dorme(50);
              r.push([...document.querySelectorAll('#hist-list small')].slice(0, 2).map((s) => s.textContent));
              r.push(await toca('.hist-remove', '#hist-list', true));
              const b = document.createElement('button'); b.dataset.hist = '999'; document.getElementById('hist-list').appendChild(b);
              r.push(await toca('[data-hist="999"]', '#hist-list'));
              T.state.listas = [{id: 'a', nome: 'A'}]; T.ui.listaAtual = ''; T.renderHist();
              r.push(await toca('.hist-add', '#hist-list', true));
              T.state.historico = []; T.renderHist(); r.push(document.getElementById('histMeta').textContent, document.getElementById('histN').hidden, document.getElementById('histBtn').hidden);
              T.state.historico = h0; T.HIST_OPEN = false; T.renderHist(); return r; }""")
            check(r[0] == "99+", f"mais de 99 no histórico ({r[0]})")
            check(r[1] == 'Com "Item 11":' and r[2] == 'Nada com "zzz" no histórico.', f"a procura no histórico ({r[1:3]})")
            check(r[3][0].startswith("Comprou 2 vezes") and r[3][1].startswith("Comprou 1 vez,"), f"as compras ({r[3]})")
            # Sem lista aberta, o item volta para a lista padrão
            check(r[4].endswith("saiu do histórico") and r[5] == "" and r[6].startswith('"Item 17" voltou'), f"tirar, o que não existe e sem lista aberta ({r[4:7]})")
            # Sem itens, o quadrinho do Histórico some, e sem a frase de explicação
            check("ficam aqui" not in r[7] and r[8] is True and r[9] is True, f"o histórico vazio: o quadrinho some ({r[7:]})")

            # -- os similares
            si = await pg.evaluate("""() => { const T = ECO_T, it = {produto: 'Arroz de Exemplo', similares: true}, x = {it: it, i: 0}, p = T.pricesOf('Arroz de Exemplo');
              const info = T.rawItem('Arroz de Exemplo'), s0 = info.similares, d0 = T.state.opcoes.lojas_diretas, b0 = T.SEARCH_IT, sv0 = T.SAVED_YES;
              const txt = (h) => renderDetached(h).textContent;
              const r = [T.similarBlock({it: {produto: 'Arroz de Exemplo'}, i: 0}, p)];
              info.similares = []; T.state.opcoes.lojas_diretas = false; r.push(txt(T.similarBlock(x, p)));
              T.state.opcoes.lojas_diretas = true; T.SEARCH_IT = {[T.norm('Arroz de Exemplo')]: {nome: 'Arroz de Exemplo', estado: 'buscando', msg: ''}}; r.push(txt(T.similarBlock(x, p))); T.SEARCH_IT = {};
              r.push(txt(T.similarBlock(x, p)));
              info.similares = [{rede: 'merc-azul', nome: 'Óleo Parecido 1 L', preco: 9, quantidade: 1, unidade: 'L'}]; r.push(txt(T.similarBlock(x, p)));
              info.similares = [{rede: 'merc-azul', nome: 'Fita Parecida 10 m', preco: 9, quantidade: 10, unidade: 'm'}]; r.push(txt(T.similarBlock(x, [])));
              info.similares = [{rede: 'merc-azul', nome: 'Arroz Parecido 5 kg', preco: 15, quantidade: 5, unidade: 'kg'}, {rede: 'merc-verde', nome: 'Arroz Outro 5 kg', preco: 16, quantidade: 5, unidade: 'kg'},
                {rede: 'merc-verde', nome: 'Arroz Caro 5 kg', preco: 30, quantidade: 5, unidade: 'kg'}];
              r.push(txt(T.similarBlock(x, p)));
              info.similares = [{rede: 'merc-azul', nome: 'Arroz Caro 5 kg', preco: 30, quantidade: 5, unidade: 'kg'}]; r.push(txt(T.similarBlock(x, p)));
              info.similares = []; T.SAVED_YES = {'Arroz de Exemplo': {em: '2026-10-01', itens: [{rede: 'merc-azul', nome: 'Arroz Guardado 5 kg', preco: 14, quantidade: 5, unidade: 'kg'}]}};
              r.push(txt(T.similarBlock(x, p)));
              info.similares = s0; T.state.opcoes.lojas_diretas = d0; T.SEARCH_IT = b0; T.SAVED_YES = sv0; return r; }""")
            check(si[0] == "", "sem os similares pedidos, nada")
            check(si[1].startswith("Os similares vêm da busca direta") and si[2] == "Buscando similares…" and si[3].startswith("Nenhum similar na última busca"),
                  f"sem similares ({si[1:4]})")
            check("por litro" in si[4] and "por metro" in si[5] and "mais em conta" not in si[5], f"em litro e em metro ({si[4:6]})")
            check("2 saem mais em conta que o item." in si[6] and "Nenhum sai mais em conta" in si[7], f"quantos saem mais em conta ({si[6:8]})")
            check("Da busca de 01/10." in si[8] and "1 sai mais em conta" in si[8], f"os similares de uma busca de antes ({si[8]})")

            # -- o Comparar sem a IA e o sair sem o Comparar
            r = await pg.evaluate("""() => { const T = ECO_T, ia = T.state.usar_ia; T.state.usar_ia = false; T.enterCompare(); const a = T.CMP;
              T.state.usar_ia = ia; let f = 0; T.leaveCompare(() => { f++; }); return [a, f]; }""")
            check(r == [None, 1], f"o Comparar sem a IA; sair sem ele ({r})")

            # -- o Selecionar: Alterar sem mudar nada, o setor, outra lista e tirar de uma lista
            r = await pg.evaluate("""async () => { const T = ECO_T;
              T.state.listas = [{id: 'semanal', nome: 'Compra semanal'}, {id: 'mensal', nome: 'Compra mensal'}];
              T.state.lista = [{produto: 'Arroz de Exemplo', listas: ['semanal', 'mensal'], escolha: {rede: 'merc-azul'}}, {produto: 'Café de Exemplo', listas: ['semanal']}];
              T.ui.listaAtual = 'semanal'; T.renderList();
              T.enterSel('arroz de exemplo'); await dorme(50);
              const r = [document.getElementById('selN').textContent];
              // 1.126.0: o Alterar é uma janela; o Salvar dela sem mudança só fecha
              await toca('#sel-edit', '#selBar'); r.push(!document.getElementById('window').hidden, document.getElementById('window-body').textContent.indexOf('Mover para a lista') >= 0);
              T.DLG.salvar(); await dorme(200); r.push(T.SELL.alt, document.getElementById('window').hidden);
              await toca('#sel-edit', '#selBar'); await toca('[data-selcampo="setor"][data-v="farmacias"]', '#selBar');
              await toca('[data-selcampo="lista"][data-v="mensal"]', '#selBar');
              await toca('#sel-save', '#selBar'); await dorme(200);
              r.push(document.getElementById('toast').textContent.trim(), T.state.lista[0].setor, T.state.lista[0].escolha === undefined, JSON.stringify(T.state.lista[0].listas));
              return r; }""")
            check(r[0] == "1 selecionado" and r[1] is True and r[2] is True and r[3] is None and r[4] is True, f"o Alterar sem mudar nada ({r[:5]})")
            check(r[5].startswith("1 item alterado") and r[6] == "farmacias" and r[7] is True and r[8] == '["mensal"]', f"o setor e a outra lista ({r[5:]})")
            r = await pg.evaluate("""async () => { const T = ECO_T; T.leaveSel(); await dorme(80);
              T.state.lista = [{produto: 'Arroz de Exemplo', listas: ['semanal', 'mensal'], setor: 'farmacias'}, {produto: 'Café de Exemplo', listas: ['semanal']}];
              T.ui.listaAtual = 'semanal'; T.renderList(); T.enterSel(); await dorme(50);
              await toca('#sel-all', ''); const n = document.getElementById('selN').textContent;
              await toca('#sel-edit', '#selBar'); await toca('[data-selcampo="setor"][data-v="auto"]', '#selBar'); await toca('#sel-save', '#selBar');
              await dorme(200); const s = T.state.lista[0].setor;
              await dorme(80); T.enterSel(); await dorme(50); await toca('#sel-all', ''); await toca('#sel-edit', '#selBar');
              await toca('#sel-remove', '#selBar'); await dorme(200); const m = document.getElementById('toast').textContent.trim();
              return [n, s, m, T.state.lista.map((x) => x.produto + ':' + (x.listas || []).join(','))]; }""")
            check(r[0] == "2 selecionados" and r[1] is None, f"todos e o setor automático ({r[:2]})")
            check(r[2].startswith("2 itens saíram de Compra semanal") and r[3] == ["Arroz de Exemplo:mensal"], f"tirar desta lista ({r[2:]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
