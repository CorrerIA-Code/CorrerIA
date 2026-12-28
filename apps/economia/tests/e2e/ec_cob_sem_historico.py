# A cobertura da tela: o navegador que recusa mexer no histórico (o Safari, depois de muitas entradas seguidas) ou guardar
# no aparelho (a janela anônima, o armazenamento bloqueado): tudo abre e fecha do mesmo jeito, só sem o Voltar do celular.
import asyncio

from base_e2e import check, resumo
from estados import CAMERA, tela

# o histórico que recusa: tudo (nem ler ele deixa), ou só as voltas (com as entradas já postas)
QUEBRA = """(tudo) => { const nao = () => { throw new DOMException('Recusado', 'SecurityError'); };
  for (const m of tudo ? ['pushState', 'replaceState', 'back', 'go', 'forward'] : ['back', 'go', 'forward']) history[m] = nao;
  if (tudo) Object.defineProperty(history, 'state', {get: nao, configurable: true}); return true; }"""

# abre e fecha cada coisa que ocupa uma entrada: [o que é, ficou aberta, fechou]
ANDA = """async () => { const r = [], ve = (id) => !el(id).hidden, fez = (n, a, f) => r.push([n, !!a, !!f]);
  const anda = async (n, abre, aberta, fecha) => { abre(); await dorme(60); const a = aberta(); fecha(); await dorme(120); fez(n, a, !aberta()); };
  await anda('Lojas', () => T.irPara('mais', 'lojas'), () => T.ui.maisTela === 'lojas' && el('v-mais').offsetWidth, () => T.irPara('lista'));
  await anda('Selecionar', () => T.entraSel(''), () => T.SELL && el('selBar') !== null, () => T.saiSel());
  await anda('Comparar', () => T.entraComparar(), () => T.CMP && ve('cmpBar'), () => T.saiComparar());
  let depois = 0; await anda('Comparar com o que vem depois', () => T.entraComparar(), () => T.CMP, () => T.saiComparar(() => { depois++; })); r.push(['o que vem depois', depois === 1, true]);
  await anda('Novo item', () => T.abreAdd(), () => ve('janela') && el('novoItem').offsetWidth, () => T.fechaJanela());
  await anda('Foto', () => T.abreFotoLb('icon.png', 'Leite'), () => ve('fotoLb'), () => el('fotoLbX').click());
  await anda('Conversa', () => T.abreChat(), () => ve('chat'), () => T.fechaChat());
  T.abreChat(); await dorme(60); await clica('#chatClip', 100); const menu = T.CHAT.menu; await clica('#chatClip', 100); T.fechaChat(); await dorme(120); r.push(['Conversa com o menu do clipe', menu, el('chat').hidden]);
  await anda('Foto na Conversa', () => T.abreCam('chat'), () => ve('codCamUI'), () => el('codCamX').click());
  return r; }"""


async def anda(pg, quando):
    r = await pg.evaluate(ANDA)
    for nome, abriu, fechou in r:
        check(abriu and fechou, f"{quando}: {nome} abre e fecha ({abriu}, {fechou})")


async def main():
    async with tela(config={"usar_ia": True}, init=CAMERA) as (pg, _api):
        await anda(pg, "com o histórico")
        await pg.evaluate(QUEBRA, False)
        await anda(pg, "sem a volta")
        await pg.evaluate(QUEBRA, True)
        await anda(pg, "sem o histórico")


asyncio.run(main())
resumo()
