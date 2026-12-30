# A cobertura da tela: o navegador que recusa mexer no histórico (o Safari, depois de muitas entradas seguidas) ou guardar
# no aparelho (a janela anônima, o armazenamento bloqueado): tudo abre e fecha do mesmo jeito, só sem o Voltar do celular.
import asyncio

from base_e2e import check, summary
from states import CAMERA, screen

# o histórico que recusa: tudo (nem ler ele deixa), ou só as voltas (com as entradas já postas)
BREAKAGE = """(tudo) => { const nao = () => { throw new DOMException('Recusado', 'SecurityError'); };
  for (const m of tudo ? ['pushState', 'replaceState', 'back', 'go', 'forward'] : ['back', 'go', 'forward']) history[m] = nao;
  if (tudo) Object.defineProperty(history, 'state', {get: nao, configurable: true}); return true; }"""

# abre e fecha cada coisa que ocupa uma entrada: [o que é, ficou aberta, fechou]
ADVANCES = """async () => { const r = [], ve = (id) => !el(id).hidden, fez = (n, a, f) => r.push([n, !!a, !!f]);
  const anda = async (n, abre, aberta, fecha) => { abre(); await dorme(60); const a = aberta(); fecha(); await dorme(120); fez(n, a, !aberta()); };
  await anda('Lojas', () => T.goTo('mais', 'lojas'), () => T.ui.maisTela === 'lojas' && el('v-mais').offsetWidth, () => T.goTo('lista'));
  await anda('Selecionar', () => T.enterSel(''), () => T.SELL && el('selBar') !== null, () => T.leaveSel());
  await anda('Comparar', () => T.enterCompare(), () => T.CMP && ve('cmpBar'), () => T.leaveCompare());
  let depois = 0; await anda('Comparar com o que vem depois', () => T.enterCompare(), () => T.CMP, () => T.leaveCompare(() => { depois++; })); r.push(['o que vem depois', depois === 1, true]);
  await anda('Novo item', () => T.openAdd(), () => ve('window') && el('new-item').offsetWidth, () => T.closeDialog());
  await anda('Foto', () => T.openPhotoLb('icon.png', 'Leite'), () => ve('photo-lb'), () => el('photo-lb-x').click());
  await anda('Conversa', () => T.opensChat(), () => ve('chat'), () => T.closeChatPanel());
  T.opensChat(); await dorme(60); await clica('#chatClip', 100); const menu = T.CHAT.menu; await clica('#chatClip', 100); T.closeChatPanel(); await dorme(120); r.push(['Conversa com o menu do clipe', menu, el('chat').hidden]);
  await anda('Foto na Conversa', () => T.openCam('chat'), () => ve('barcode-cam-ui'), () => el('barcode-cam-x').click());
  return r; }"""


async def advances(pg, when):
    r = await pg.evaluate(ADVANCES)
    for name, did_open, did_close in r:
        check(did_open and did_close, f"{when}: {name} abre e fecha ({did_open}, {did_close})")


async def main():
    async with screen(config={"usar_ia": True}, init=CAMERA) as (pg, _api):
        await advances(pg, "com o histórico")
        await pg.evaluate(BREAKAGE, False)
        await advances(pg, "sem a volta")
        await pg.evaluate(BREAKAGE, True)
        await advances(pg, "sem o histórico")


asyncio.run(main())
summary()
