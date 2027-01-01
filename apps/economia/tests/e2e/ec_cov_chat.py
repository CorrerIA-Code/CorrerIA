# A cobertura da tela: os caminhos da Conversa, do Código de barras e da Memória da IA que o ec_chat, o ec_code e o ec_memoria não passam: os
# anexos (o arquivo que não é foto, o PDF grande, o limite de fotos, a foto que não abre, a foto sem nome, o PDF que vai sozinho, tirar um), a
# resposta do exemplo (o Compare, o Vale a pena, os arquivos), as ações sugeridas (já na lista, sem lista aberta, de volta do histórico, o item que
# saiu, o Comprei duas vezes, a ação feita), o Editar perguntas, a procura pelo código (o que o servidor responde, sem conexão, a resposta de um
# código antigo) e as frases da Memória sem a data. Pelo window.ECO_T (inside.py); itens, códigos e frases inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-azul", "Mercado Azul", 0.8)])],
           "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"},
       "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Café de Exemplo"}],
       "historico": [{"produto": "Feijão de Exemplo", "compras": ["2026-10-01"], "saiu": "2026-10-02"}]}

# o aviso (toast) depois de uma função assíncrona
NOTICE = """() => { window.aviso = async (f, ms = 200) => { const t = document.getElementById('toast'); await quieto(); t.hidden = true; t.textContent = '';
  const r = await f(); await dorme(ms); await quieto(); return [t.hidden ? '' : t.textContent.trim(), r]; };
  window.png = () => new Promise((ok) => { const c = document.createElement('canvas'); c.width = 4; c.height = 4; c.toBlob(ok, 'image/png'); });
  return true; }"""

# o fetch do api/produto-por-codigo troca pela resposta pedida (ou cai)
CODE = """async ([ean, resp]) => { const f0 = window.fetch;
  window.fetch = (u, o) => { if (String(u).indexOf('produto-por-codigo') < 0) return f0(u, o);
    if (resp === 'cai') return Promise.reject(new TypeError('Failed to fetch'));
    if (resp === 'outro') { ECO_T.CODE_ID.ean = '0000000000000'; return Promise.resolve({json: () => Promise.resolve({ok: true, nome: 'X'})}); }
    return Promise.resolve({json: () => Promise.resolve(resp)}); };
  document.getElementById('barcode-result').hidden = true; document.getElementById('barcode-name').value = '';
  try { ECO_T.findCode(ean); await dorme(150); } finally { window.fetch = f0; }
  return [document.getElementById('barcode-msg').textContent, document.getElementById('barcode-result').hidden, document.getElementById('barcode-name').value]; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(NOTICE)

            # -- os anexos da Conversa
            a = await pg.evaluate("""async () => { const T = ECO_T, C = T.CHAT, r = []; C.arqs = [];
              r.push(await aviso(() => T.putFiles([new File(['oi'], 'nota.txt', {type: 'text/plain'})])));
              r.push(await aviso(() => T.putFiles([new File([new ArrayBuffer(16 * 1024 * 1024)], 'grande.pdf', {type: 'application/pdf'})])));
              r.push(await aviso(() => T.putFiles([new File(['%PDF-1.4'], 'Nota.PDF', {type: ''})]), 300)); r.push(C.arqs.map((x) => x.nome + ':' + x.pdf));
              const img = await png(); r.push(await aviso(() => T.putFiles([img]), 400)); r.push(C.arqs.map((x) => x.nome + ':' + x.pdf));
              r.push(await aviso(() => T.putFiles([new File(['nao e foto'], 'ruim.jpg', {type: 'image/jpeg'})]), 400));
              C.arqs = Array.from({length: 9}, (_, i) => ({nome: 'F' + i + '.jpg', pdf: false, b64: 'x'}));
              r.push(await aviso(() => T.putFiles([img]), 400));
              T.renderFiles(); const rm = document.querySelector('#chat-files [data-chat-arq-rm="0"]'); if (rm) rm.click(); r.push(C.arqs.length);
              C.arqs = []; T.renderFiles(); return r; }""")
            check(a[0][0] == "Escolha uma foto ou um PDF." and a[1][0] == "O arquivo passa de 15 MB. Escolha um menor.", f"o que não é foto; o PDF grande ({a[:2]})")
            check(a[3] == ["Nota.PDF:true"] and a[5] == ["Nota.PDF:true", "Foto 2.jpg:false"], f"o PDF; 1.89.0: a foto sem nome fica junto do PDF ({a[3]}, {a[5]})")
            check(a[6][0] == "Não consegui abrir essa foto. Use JPG ou PNG.", f"a foto que não abre ({a[6]})")
            check(a[7][0] == "" and a[8] == 9, f"dez arquivos na mensagem; tirar um ({a[7:]})")

            # -- a resposta do exemplo
            ex = await pg.evaluate("""() => { const T = ECO_T, C = T.CHAT, m0 = C.msgs, e0 = C.envArqs, l0 = T.state.lista, r = [];
              C.msgs = [{de: 'eu', texto: 'Compare os dois', web: true}]; r.push(T.chatSample().resposta);
              C.msgs = [{de: 'eu', texto: 'Vale a pena? Café', web: true}]; r.push(T.chatSample().resposta);
              C.msgs = [{de: 'eu', texto: 'Olha'}]; C.envArqs = [{}, {}]; r.push(T.chatSample().resposta); C.envArqs = [{}]; r.push(T.chatSample().resposta);
              C.envArqs = []; T.state.lista = ['Detergente 500 ml', 'Papel toalha', 'Sabonete'].map((p) => ({produto: p, compras: []}));
              r.push(T.chatSample().acoes.map((x) => x.tipo));
              C.msgs = m0; C.envArqs = e0; T.state.lista = l0; return r; }""")
            check(ex[0].startswith("No Home Assistant, a sua IA compara") and ex[1].startswith("Depende."), f"o Compare e o Vale a pena ({ex[:2]})")
            check("os 2 arquivos" in ex[2] and "o arquivo (" in ex[3] and ex[4] == ["abrir"], f"os arquivos; tudo já na lista ({ex[2:]})")
            # o Vale a pena sem a IA não abre nada; o enviar sem texto nada faz
            r = await pg.evaluate("""() => { const T = ECO_T, ia = T.state.usar_ia; T.state.usar_ia = false;
              T.ratesOffer({produto: 'Café', preco_oferta: 10, rede: 'merc-azul'}); const a = T.CHAT.aberto; T.state.usar_ia = ia;
              const n = T.CHAT.msgs.length; T.sendsChat('   '); return [!!a, T.CHAT.msgs.length === n]; }""")
            check(r == [False, True], f"o Vale a pena sem a IA; enviar vazio ({r})")

            # -- a foto da mensagem que falhou vai com a seguinte; a que já foi respondida e a de outra conversa, não
            r = await pg.evaluate("""async () => { const T = ECO_T, C = T.CHAT, f0 = window.fetch, m0 = C.msgs, went = []; let fails = true;
              const foto = (n) => ({nome: n + '.jpg', pdf: false, b64: 'data:image/jpeg;base64,' + n});
              window.fetch = (u, o) => { if (String(u).indexOf('api/chat') < 0) return f0(u, o);
                went.push((JSON.parse(o.body).anexos || []).map((x) => x.nome)); return fails ? Promise.reject(new TypeError('Failed to fetch'))
                  : Promise.resolve({ok: true, status: 200, headers: {get: () => 'application/json'}, json: () => Promise.resolve({resposta: 'Vi.', acoes: []})}); };
              const send = async (t, arqs) => { C.arqs = arqs || []; T.sendsChat(t); await dorme(60); };
              try { C.msgs = []; C.envArqs = [];
                await send('o que é isto?', [foto('a')]); await send('e agora?', [foto('a'), foto('b')]); fails = false; await send('me ouve?'); await send('obrigada');
                fails = true; await send('e esta?', [foto('c')]); document.getElementById('chat-new').click(); fails = false; await send('bom dia');
              } finally { window.fetch = f0; C.msgs = m0; C.envArqs = []; C.arqs = []; T.renderChat(); }
              return went; }""")
            check(r == [["a.jpg"], ["a.jpg", "b.jpg"], ["a.jpg", "b.jpg"], [], ["c.jpg"], []], f"a foto de uma mensagem que falhou vai na seguinte, uma vez só ({r})")

            # -- a foto que a IA recusou não volta: a pessoa segue perguntando. O Tentar de novo a leva outra vez, e a falha do servidor continua a levar
            r = await pg.evaluate("""async () => { const T = ECO_T, C = T.CHAT, f0 = window.fetch, m0 = C.msgs, went = []; let answer;
              window.fetch = (u, o) => { if (String(u).indexOf('api/chat') < 0) return f0(u, o);
                const n = (JSON.parse(o.body).anexos || []).length; went.push(n); const [st, j] = n ? answer : [200, {resposta: 'R$ 10,00.', acoes: []}];
                return Promise.resolve({ok: st === 200, status: st, headers: {get: () => 'application/json'}, json: () => Promise.resolve(j)}); };
              const send = async (t, arqs) => { C.arqs = arqs || []; T.sendsChat(t); await dorme(60); }, foto = () => [{nome: 'a.jpg', pdf: false, b64: 'data:image/jpeg;base64,QUJD'}];
              const last = () => C.msgs[C.msgs.length - 1].de, out = [];
              try { for (const a of [[400, {erro: 'A IA escolhida no Home Assistant não lê imagens.', arquivo_recusado: true}], [413, {erro: 'O pedido é grande demais.'}], [400, {erro: 'A IA não respondeu. Tente de novo.'}]]){
                  C.msgs = []; C.envArqs = []; went.length = 0; answer = a;
                  await send('o que é isto?', foto()); document.querySelector('[data-chat-repete]').click(); await dorme(60);
                  await send('quanto está o café?'); await send('e o arroz?'); out.push([went.slice(), last()]); }
              } finally { window.fetch = f0; C.msgs = m0; C.envArqs = []; C.arqs = []; T.renderChat(); }
              return out; }""")
            check(r == [[[1, 1, 0, 0], "ia"], [[1, 1, 0, 0], "ia"], [[1, 1, 1, 1], "erro"]], f"a foto recusada não vai na pergunta seguinte ({r})")

            # -- as ações sugeridas
            ac = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              r.push(await aviso(async () => T.doChatAction({tipo: 'por_na_lista', produto: 'arroz de exemplo'})));
              r.push(await aviso(async () => T.doChatAction({tipo: 'por_na_lista', produto: 'Feijão de Exemplo'})));
              r.push(await aviso(async () => T.doChatAction({tipo: 'tirar_da_lista', produto: 'Nada de Exemplo'})));
              r.push(await aviso(async () => T.doChatAction({tipo: 'comprei', produto: 'Café de Exemplo'})));
              r.push(await aviso(async () => T.doChatAction({tipo: 'comprei', produto: 'Café de Exemplo'})));
              const cafe = T.state.lista.find((x) => x.produto === 'Café de Exemplo'); r.push(cafe.compras.length);
              r.push(await aviso(async () => T.doChatAction({tipo: 'outra', produto: 'Café de Exemplo'})));
              T.state.opcoes.listas = true; T.state.listas = [{id: 'a', nome: 'A'}]; T.ui.listaAtual = '';
              r.push(await aviso(async () => T.doChatAction({tipo: 'por_na_lista', produto: 'Leite de Exemplo'})));
              // 1.152.0: o Comprei da Conversa marca o item nas listas prontas dele e recomeça a Reposição, como o da lista
              T.state.lista.find((x) => x.produto === 'Café de Exemplo').listas = ['a']; const rep = T.state.reposicao;
              T.state.reposicao = [{id: 'r1', nome: 'Café de Exemplo', cada: 20, unidade: 'dia', desde: '2026-10-01'}];
              await aviso(async () => T.doChatAction({tipo: 'comprei', produto: 'Café de Exemplo'}));
              r.push([T.state.listas[0].comprados, T.state.reposicao[0].desde === T.todayISO()]); T.state.reposicao = rep; T.RESTOCK_COMP = null; T.renderRestockBought();
              T.state.opcoes.listas = false; T.state.listas = [];
              return r; }""")
            check(ac[0] == ['"Arroz de Exemplo" já está na lista', True], f"já na lista ({ac[0]})")
            check(ac[1] == ['"Feijão de Exemplo" voltou para a lista', True], f"de volta do histórico ({ac[1]})")
            check(ac[2] == ['"Nada de Exemplo" não está mais na lista', False], f"o item que saiu ({ac[2]})")
            check(ac[3][0] == "Compra registrada: Café de Exemplo" and ac[5] == 1, f"o Comprei duas vezes, uma compra ({ac[3:6]})")
            check(ac[6] == ["", False] and ac[7] == ["Abra uma lista para pôr itens.", False], f"a ação que não existe; sem lista aberta ({ac[6:]})")
            check(ac[8] == [["cafe de exemplo"], True], f"o Comprei marca na lista pronta e recomeça a Reposição ({ac[8]})")
            # o toque numa ação já feita ou que não existe
            r = await pg.evaluate("""async () => { const T = ECO_T, C = T.CHAT, m0 = C.msgs;
              C.msgs = [{de: 'ia', texto: 'Pronto', acoes: [{tipo: 'comprei', produto: 'Café de Exemplo', feito: true}]}]; T.renderChat();
              const ul = document.getElementById('chatMsgs'), b = document.createElement('button'); b.dataset.chatA = '5'; b.dataset.chatM = '0'; ul.appendChild(b);
              const r = [await aviso(async () => { b.click(); }), await aviso(async () => { const x = ul.querySelector('[data-chat-a="0"]'); if (x) x.click(); return !!x; })];
              C.msgs = m0; T.renderChat(); return r; }""")
            check(r == [["", None], ["", True]], f"a ação feita e a que não existe ({r})")

            # -- Editar perguntas
            foot = await pg.evaluate("""async () => { const T = ECO_T, C = T.CHAT, box = document.getElementById('chatSug'), r = [];
              const toca = (o, x = {}) => { const b = document.createElement('button'); b.dataset.chatEd = o; Object.entries(x).forEach(([k, v]) => { b.dataset[k] = v; }); box.appendChild(b); b.click(); };
              C.rapidas = true; toca('abrir'); const n0 = C.ed.lista.length;
              toca('tirar', {i: '0'}); r.push(C.ed.lista.length === n0 - 1);
              toca('por', {t: C.ed.lista[0]}); r.push(C.ed.lista.length === n0 - 1);
              toca('por', {t: 'Pergunta nova de exemplo?'}); r.push(C.ed.lista.length === n0);
              toca('add'); r.push(C.ed.lista.length === n0);
              const tx = document.getElementById('chatEdTxt');
              if (tx) { tx.value = 'Outra pergunta de exemplo?'; tx.dispatchEvent(new Event('input', {bubbles: true}));
                tx.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); }
              r.push(C.ed.lista.indexOf('Outra pergunta de exemplo?') >= 0);
              const q = box.querySelector('[data-ed-q]');
              if (q) { q.value = 'Mudada de exemplo?'; q.dispatchEvent(new Event('input', {bubbles: true})); q.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); }
              r.push(C.ed.lista.indexOf('Mudada de exemplo?') >= 0);
              toca('padrao'); r.push(C.ed.lista.join('|') === T.defaultQuestions().join('|'));
              toca('pronto'); r.push(C.ed, JSON.stringify(T.questions()) === JSON.stringify(T.defaultQuestions()));
              toca('abrir'); C.ed.rascunho = 'Uma a mais de exemplo?'; toca('pronto'); r.push(T.questions().indexOf('Uma a mais de exemplo?') >= 0);
              toca('abrir'); C.ed.lista = T.defaultQuestions().slice(); toca('pronto');
              C.rapidas = false; T.renderSug(); return r; }""")
            check(foot == [True, True, True, True, True, True, True, None, True, True], f"o Editar perguntas ({foot})")

            # -- o Código de barras: o número de 12, o que já está na lista e as respostas do servidor
            await pg.evaluate("() => { ECO_T.state.lista[0].ean = '4006381333931'; }")
            c = await pg.evaluate(CODE, ["4006381333931", {}])
            check(c[0] == 'Já está na lista: "Arroz de Exemplo".', f"o código já na lista ({c})")
            c = await pg.evaluate(CODE, ["036000291452", {"ok": True, "fonte": "Open Food Facts", "nome": "Leite de Exemplo", "na_lista": ["Leite Antigo"]}])
            check(c[0].startswith("Achei no Open Food Facts.") and 'já foi achado para "Leite Antigo"' in c[0] and c[1] is False and c[2] == "Leite de Exemplo",
                  f"o número de 12 dígitos; achado no Open Food Facts ({c})")
            c = await pg.evaluate(CODE, ["036000291452", {"ok": True, "fonte": "Mercado Azul", "preco": 9.9}])
            check(c[0].startswith("Achei no Mercado Azul, por R$") and c[2] == "", f"achado numa loja, com o preço ({c})")
            c = await pg.evaluate(CODE, ["036000291452", {"ok": True, "fonte": "Mercado Azul", "nome": "Leite"}])
            check(c[0] == "Achei no Mercado Azul. Confira o nome e ponha na lista.", f"achado numa loja, sem o preço ({c})")
            c = await pg.evaluate(CODE, ["036000291452", {"ok": False}])
            check(c[0] == "Não achei esse código." and c[1] is True, f"não achado ({c})")
            c = await pg.evaluate(CODE, ["036000291452", {"ok": False, "ean": "0036000291452", "msg": "Sem o nome."}])
            check(c[0] == "Sem o nome." and c[1] is False, f"não achado, com o código ({c})")
            c = await pg.evaluate(CODE, ["036000291452", "cai"])
            check(c[0] == "Sem conexão com o Home Assistant.", f"sem conexão ({c})")
            c = await pg.evaluate(CODE, ["036000291452", "outro"])
            check(c[0].startswith("Procurando o produto"), f"a resposta de um código antigo não conta ({c})")
            # pôr na lista sem lista aberta
            r = await pg.evaluate("""() => { const T = ECO_T; T.CODE_ID.ean = '0036000291452'; document.getElementById('barcode-name').value = 'Leite de Exemplo';
              T.state.opcoes.listas = true; T.state.listas = [{id: 'a', nome: 'A'}]; T.ui.listaAtual = '';
              document.getElementById('barcode-by').click(); const m = document.getElementById('barcode-msg').textContent;
              T.state.opcoes.listas = false; T.state.listas = []; return m; }""")
            check(r == "Abra uma lista para pôr itens.", f"o código sem lista aberta ({r})")

            # -- a Memória da IA: frases sem a data, com e sem quem
            me = await pg.evaluate("""() => { const T = ECO_T, m0 = T.MEM;
              T.MEM = {lista: [{id: 'a', texto: 'Frase de exemplo um', app: 'EconomIA'}, {id: 'b', texto: 'Frase de exemplo dois', em: 'x', app: 'ResolvIA', quem: 'Ana'}], max: 60};
              T.renderMemory(); const r = [...document.querySelectorAll('#mem-list small')].map((s) => s.textContent);
              const i = document.getElementById('mem-search-in'); i.value = 'nada disso'; i.dispatchEvent(new Event('input', {bubbles: true}));
              r.push(document.getElementById('mem-search-nothing').hidden); i.value = ''; i.dispatchEvent(new Event('input', {bubbles: true}));
              T.MEM = null; T.renderMemory(); r.push(document.getElementById('mem-search').hidden); T.MEM = m0; T.renderMemory(); return r; }""")
            check(me == ["EconomIA", "ResolvIA · Ana", False, True], f"a Memória sem a data ({me})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
