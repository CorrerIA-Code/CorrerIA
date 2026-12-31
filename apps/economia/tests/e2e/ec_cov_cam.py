# A cobertura da tela: os caminhos da câmera do app (o Código de barras e o Tirar foto da Conversa) e do leitor de código que o ec_code e o ec_chat
# não passam: a câmera de mentira (um canvas que vira vídeo), o leitor do navegador que falha, que não acha e que acha, a câmera recusada ou quebrada
# (nos dois modos), o Esc e o Voltar com a câmera aberta, a foto da Conversa, a câmera sem https, a foto do código lida pelo leitor do navegador ou
# pelo leitor próprio (um EAN-13 desenhado no canvas) e a imagem que não abre. Pelo window.ECO_T (inside.py); o código de barras é o de um
# exemplo de livro (4006381333931).
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-azul", "Mercado Azul", 0.8)])], "lista": []}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"}, "lista": [{"produto": "Arroz de Exemplo"}]}

# a câmera de mentira (um canvas colorido que vira vídeo; window.CAM_ERRO a recusa), o leitor do navegador de mentira
# (window.DET: 'quebra' no new, ou a fila do que cada detect devolve: 'falha' ou a lista) e o EAN-13 desenhado num canvas
FAKE = """() => {
  window.CAM_ERRO = null;
  const md = navigator.mediaDevices || {};
  Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {getUserMedia: (c) => {
    if (window.CAM_ERRO) return Promise.reject(Object.assign(new Error('falsa'), {name: window.CAM_ERRO}));
    const cv = document.createElement('canvas'); cv.width = 64; cv.height = 48; const x = cv.getContext('2d');
    setInterval(() => { x.fillStyle = '#' + Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0'); x.fillRect(0, 0, 64, 48); }, 50);
    return Promise.resolve(cv.captureStream(20)); }}});
  window.DET = [];
  window.BarcodeDetector = function (o) { FORM = o.formats; if (window.DET === 'quebra' || (window.DET && window.DET.soBarras && FORM.length > 3)) throw new Error('sem formato'); };
  BarcodeDetector.prototype.detect = () => { const r = Array.isArray(window.DET) ? window.DET.shift() : null;
    return r === 'falha' ? Promise.reject(new Error('falhou')) : Promise.resolve(r || []); };
  const L = ['3211', '2221', '2122', '1411', '1132', '1231', '1114', '1312', '1213', '3112'].map((x) => x.split('').map(Number));
  const PAR = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];
  const mod = (w, bar) => w.map((n, i) => String((i % 2 === 0) === bar ? 1 : 0).repeat(n)).join('');
  window.ean13 = (cod) => { const d = cod.split('').map(Number), p = PAR[d[0]];
    let m = '101'; for (let i = 1; i <= 6; i++) m += mod(p[i - 1] === 'L' ? L[d[i]] : L[d[i]].slice().reverse(), false);
    m += '01010'; for (let i = 7; i <= 12; i++) m += mod(L[d[i]], true); m += '101';
    const u = 4, cv = document.createElement('canvas'); cv.width = m.length * u + 80; cv.height = 160; const x = cv.getContext('2d');
    x.fillStyle = '#fff'; x.fillRect(0, 0, cv.width, cv.height); x.fillStyle = '#000';
    for (let i = 0; i < m.length; i++) if (m[i] === '1') x.fillRect(40 + i * u, 10, u, 140);
    return cv; };
  window.blob = (cv, tipo = 'image/png') => new Promise((ok) => cv.toBlob(ok, tipo));
  window.msgCod = () => document.getElementById('barcode-msg').textContent;
  return true; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("filechooser", lambda fc: None)
            await on_the_inside(pg, app.url)
            await pg.evaluate(FAKE)

            # -- o leitor do navegador: falha, não acha e acha (o UPC-A de 12 vira 13)
            r = await pg.evaluate("""async () => { const T = ECO_T, f0 = window.fetch;
              window.fetch = (u, o) => String(u).indexOf('produto-por-codigo') >= 0 ? Promise.resolve({json: () => Promise.resolve({ok: false})}) : f0(u, o);
              DET = ['falha', [], [{rawValue: '123'}], [{rawValue: '036000291452'}]]; T.abreCodLeitura && T.abreCodLeitura();
              T.openCam('codigo'); await dorme(400); const a = !document.getElementById('barcode-cam-ui').hidden;
              for (let i = 0; i < 30 && T.CAM; i++) await dorme(150);
              window.fetch = f0; return [a, T.CAM, document.getElementById('barcode-num').value, document.getElementById('barcode-cam-ui').hidden]; }""")
            check(r == [True, None, "0036000291452", True], f"o leitor do navegador falha, não acha e acha ({r})")
            # o leitor que não abre: a câmera fica, sem ler; o X fecha
            r = await pg.evaluate("""async () => { const T = ECO_T; DET = 'quebra'; T.openCam('codigo'); await dorme(300); const a = !!T.CAM && !T.CAM.timer;
              document.getElementById('barcode-cam-x').click(); T.closeCam(); return [a, T.CAM]; }""")
            check(r == [True, None], f"sem o leitor do navegador, a câmera abre; o X fecha ({r})")
            # o Esc e o Voltar com a câmera aberta
            r = await pg.evaluate("""async () => { const T = ECO_T; DET = []; T.openCam('codigo'); await dorme(300);
              document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); await dorme(100); const a = T.CAM;
              T.openCam('codigo'); await dorme(300); history.back(); await dorme(200); return [a, T.CAM]; }""")
            check(r == [None, None], f"o Esc e o Voltar fecham ({r})")
            # dois toques antes de a câmera responder: uma câmera só, que o X desliga
            r = await pg.evaluate("""async () => { const T = ECO_T, md = navigator.mediaDevices, abre = md.getUserMedia, vieram = [];
              md.getUserMedia = async (c) => { await dorme(300); const s = await abre(c); vieram.push(s); return s; };
              DET = []; T.openCam('codigo'); await dorme(50); T.openCam('codigo'); await dorme(600);
              document.getElementById('barcode-cam-x').click(); await dorme(200); md.getUserMedia = abre;
              return [vieram.length, vieram.filter((s) => s.active).length, T.CAM]; }""")
            check(r == [1, 0, None], f"dois toques ligam uma câmera só, e fechar a desliga ({r})")
            # a câmera recusada e quebrada, nos dois modos
            r = await pg.evaluate("""async () => { const T = ECO_T, t = document.getElementById('toast'), r = [];
              for (const e of ['NotAllowedError', 'NotReadableError']) { CAM_ERRO = e; T.openCam('codigo'); await dorme(80); r.push(msgCod(), document.getElementById('barcode-gal').hidden);
                t.hidden = true; T.openCam('chat'); await dorme(80); r.push(t.textContent); }
              CAM_ERRO = null; return r; }""")
            check(r[0] == "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant nas configurações do celular, ou escolha uma foto." and r[1] is False and r[2] == "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant nas configurações do celular, ou escolha uma foto.",
                  f"a câmera recusada ({r[:3]})")
            check(r[3] == "Não consegui abrir a câmera. Você pode escolher uma foto." and r[5] == "Não consegui abrir a câmera. Você pode escolher uma foto.", f"a câmera quebrada ({r[3:]})")
            # No site, a câmera se libera no navegador e quem não recebe os avisos liga em A sua conta; no Home Assistant, o de sempre
            sentences = """async () => { const T = ECO_T, p0 = T.AV_PEOPLE, r = [];
              const nota = () => { const d = renderDetached(T.whoGets('lojas', 'lojas')); return [...d.querySelectorAll('.sec-meta')].map((x) => x.textContent); };
              const para = T.state.lojas_para; T.state.lojas_para = ['person.beto'];
              T.AV_PEOPLE = {pessoas: [{id: 'person.beto', nome: 'Beto', celular: false, eu: true}]}; r.push(...nota());
              T.AV_PEOPLE = {pessoas: []}; r.push(...nota());
              T.AV_PEOPLE = p0; T.state.lojas_para = para;
              CAM_ERRO = 'NotAllowedError'; T.openCam('codigo'); await dorme(80); r.push(msgCod()); CAM_ERRO = null; return r; }"""
            r = await pg.evaluate(sentences)
            check(r == ["Sem celular para Beto: ligue o celular à pessoa no Home Assistant.", "Nenhum celular ligado a você no Home Assistant.",
                        "Nenhuma pessoa da casa no Home Assistant.", "Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).",
                        "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant nas configurações do celular, ou escolha uma foto."],
                  f"dentro do Home Assistant, as frases de sempre ({r})")
            await pg.evaluate("() => { window.parent = {correriaSite: {base: 'site', apps: [], pessoa: 'Ana', conta: '#'}}; }")
            my_one = "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue."
            r = await pg.evaluate(sentences)
            check(r == ["Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta.", my_one, "Nenhuma pessoa cadastrada no site.", my_one,
                        "Sem permissão para usar a câmera. Libere a câmera para este site nas permissões do navegador, ou escolha uma foto."],
                  f"no site, A sua conta e o navegador ({r})")
            await pg.evaluate("() => { window.parent = window; }")

            # -- a foto da Conversa: o botão antes do vídeo nada faz; depois, a foto vai para os anexos
            r = await pg.evaluate("""async () => { const T = ECO_T; T.CHAT.arqs = []; T.openCam('chat'); await dorme(30);
              const v = document.getElementById('barcode-video'); const w0 = v.videoWidth; if (!w0) document.getElementById('barcode-cam-photo').click();
              for (let i = 0; i < 20 && !v.videoWidth; i++) await dorme(100);
              const r = [document.getElementById('barcode-cam-ui').classList.contains('is-free'), document.getElementById('barcode-cam-gal').hidden];
              document.getElementById('barcode-cam-photo').click(); await dorme(600);
              // 1.89.0: a câmera fica aberta para a próxima foto, com quantas; o Pronto fecha
              r.push(!!T.CAM, document.getElementById('barcode-cam-tip').textContent, !document.getElementById('barcode-cam-ready').hidden);
              document.getElementById('barcode-cam-ready').click(); await dorme(100);
              r.push(T.CAM, T.CHAT.arqs.map((a) => a.nome)); T.CHAT.arqs = []; T.renderFiles(); return r; }""")
            check(r == [True, True, True, "1 foto. Tire outra ou toque em Pronto.", True, None, ["Foto 1.jpg"]], f"a foto da Conversa ({r})")
            # Sem máximo: a câmera fica aberta até o Pronto, também depois da sexta foto
            r = await pg.evaluate("""async () => { const T = ECO_T; T.CHAT.arqs = [1, 2, 3, 4].map((i) => ({nome: 'F' + i, pdf: false, b64: 'x'}));
              T.openCam('chat'); const v = document.getElementById('barcode-video'); for (let i = 0; i < 20 && !v.videoWidth; i++) await dorme(100);
              const b = document.getElementById('barcode-cam-photo'); b.click(); await dorme(600); b.click(); await dorme(600);
              const a = !!T.CAM; document.getElementById('barcode-cam-ready').click(); await dorme(100);
              const r = [a, T.CAM, T.CHAT.arqs.map((x) => x.nome).slice(4)]; T.CHAT.arqs = []; T.renderFiles(); return r; }""")
            check(r == [True, None, ["Foto 5.jpg", "Foto 6.jpg"]], f"depois da sexta foto, a câmera continua; o Pronto fecha ({r})")
            # a foto do código pela câmera: vai para o leitor
            r = await pg.evaluate("""async () => { const T = ECO_T, l0 = T.readCodePhoto; let lido = null; T.readCodePhoto = (bl) => { lido = bl && bl.type; };
              DET = []; T.openCam('codigo'); const v = document.getElementById('barcode-video'); for (let i = 0; i < 20 && !v.videoWidth; i++) await dorme(100);
              document.getElementById('barcode-cam-photo').click(); await dorme(500); T.readCodePhoto = l0; return [lido, T.CAM]; }""")
            check(r == ["image/jpeg", None], f"a foto do código vai para o leitor ({r})")

            # -- sem https: a câmera não abre, a galeria sim
            r = await pg.evaluate("""() => { const T = ECO_T, d = Object.getOwnPropertyDescriptor(navigator, 'mediaDevices');
              Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: undefined});
              document.getElementById('barcode-by-photo').click(); const r = [msgCod(), document.getElementById('barcode-gal').hidden];
              Object.defineProperty(navigator, 'mediaDevices', d); DET = []; document.getElementById('barcode-by-photo').click();
              r.push(document.getElementById('barcode-gal').hidden); T.closeCam(); return r; }""")
            check(r[0] == "" and r[1] is False and r[2] is True, f"sem https ({r})")

            # -- a foto do código: o leitor do navegador, o leitor próprio e a imagem que não abre
            r = await pg.evaluate("""async () => { const T = ECO_T, cv = ean13('4006381333931'), bl = await blob(cv), r = [];
              DET = [[{rawValue: '036000291452'}]]; r.push(await T.readPhotoCode(bl));
              DET = [[{rawValue: '1'}]]; r.push(await T.readPhotoCode(bl));
              DET = ['falha']; r.push(await T.readPhotoCode(bl));
              DET = 'quebra'; r.push(await T.readPhotoCode(bl));
              const v = document.createElement('canvas'); v.width = 300; v.height = 200; const x = v.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 300, 200);
              for (let i = 0; i < 300; i += 7) { x.fillStyle = '#000'; x.fillRect(i, 0, 3, 200); }
              r.push(await T.readPhotoCode(await blob(v)));
              r.push(await T.readPhotoCode(new Blob(['nao e imagem'], {type: 'image/png'})));
              r.push(T.decodeEAN(ean13('5901234123457')));
              DET = []; return r; }""")
            check(r[0] == "0036000291452", f"o leitor do navegador ({r[0]})")
            # O navegador que recusa algum dos códigos novos fica só com os de barras
            f = await pg.evaluate("""async () => { DET = Object.assign([[{rawValue: '036000291452'}]], {soBarras: true});
              const r = [await ECO_T.readPhotoCode(await blob(ean13('4006381333931'))), FORM]; DET = []; return r; }""")
            check(f == ["0036000291452", ["ean_13", "ean_8", "upc_a"]], f"sem os formatos novos ({f})")
            check(r[1] == r[2] == r[3] == "4006381333931", f"o leitor próprio, quando o do navegador não lê ({r[1:4]})")
            check(r[4] is None and r[5] is None and r[6] == "5901234123457", f"as listras sem código, a imagem que não abre e outro código ({r[4:]})")
            ea = await pg.evaluate("[ECO_T.eanOf([{rawValue: '036000291452'}]), ECO_T.eanOf([{rawValue: '12'}, {}]), ECO_T.eanOf(null), ECO_T.validEan('123')]")
            check(ea == ["0036000291452", None, None, False], f"o código lido ({ea})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
