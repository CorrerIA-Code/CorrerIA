"""Os valores da IA são os da tela, conferidos no app.js de verdade: os mesmos dados abertos na tela e passados para a Conversa e as ferramentas do
CorrerIA dão o mesmo valor de hoje de cada investimento, o mesmo patrimônio do placar do Agora (com Somar os bens ligado e desligado, e com
Corrigir valores pelo rendimento ligado e desligado) e o mesmo caixa (o saldo de hoje e o que entrou e saiu no mês). O test_ai_values.py confere
a parte da IA sozinha.

Dados inventados (Ana, Beto, Banco Azul); o relógio da tela parado em 02/11/2026."""
import json
import unittest

from tests.screen_base import Screen, BANKS, TODAY
from tests.test_ai_values import HOME, INDICES, data as dados_ia
from services import calc  # noqa: E402  (o screen_base já pôs o app no caminho)
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402

# a conta do placar do Agora (start_screen, no app.js), sem arredondar
SCREEN_WEALTH = """(() => {
  const B = T.assetsOn() ? T.S.bens : null;
  const meus = T.byScope('meu'), tm = T.totalsList(meus.filter(i => i.tipo !== 'bens'));
  const bensT = (B ? B.hoje : 0) + meus.filter(i => i.tipo === 'bens').reduce((a, i) => a + T.todayValue(i), 0);
  const terc = T.totalsList(T.byScope('terc')).total;
  const rot = document.querySelector('#app .scoreboard-num')?.getAttribute('aria-label') || '';
  return { patrimonio: tm.total + bensT, investido: tm.total, bens: bensT, de_outras_pessoas: terc, rende_por_mes: tm.mes, rotulo: rot };
})()"""


def data(**settings):
    d = dados_ia(**settings)
    d["indices"] = dict(INDICES)
    d["bancos"] = json.loads(json.dumps(BANKS))
    for i in d["investimentos"]:
        if i.get("banco"):
            i["banco"] = "b-azul"
    return d


class AIValues(Screen):
    def open_with(self, d, assets=None):
        self.open_(json.loads(json.dumps(d)), assets=assets)
        return self.js("T.S.d")  # como a tela guardou (normalizado)

    def screen_values(self):
        return dict(self.js("T.S.d.investimentos.map(i => [i.id, T.todayValue(i)])"))

    def ai_wealth(self, d, assets):
        t, _ = F.call_fn("investimentos", {}, d, TODAY, assets=assets)
        return json.loads(t)

    def check(self, d, assets=None):
        seen = self.open_with(d, assets)
        screen = self.screen_values()
        ia = self.ai_wealth(seen, assets)
        for i in ia["investimentos"]:
            self.assertAlmostEqual(i["valor_hoje"], screen[i["id"]], delta=0.006, msg=f"{i['nome']}: o valor de hoje da IA é o da tela")
        p = self.js(SCREEN_WEALTH)
        for k in ("patrimonio", "investido", "bens", "de_outras_pessoas", "rende_por_mes"):
            self.assertAlmostEqual(ia["patrimonio"][k], p[k], delta=0.006, msg=f"{k}: o da IA é o da tela")
        # o placar mostra o mesmo número, em reais inteiros, e a Conversa recebe o mesmo
        self.assertEqual(p["rotulo"].replace("\xa0", " "), "Patrimônio de R$ " + f"{round(p['patrimonio']):,}".replace(",", "."))
        row = next(l for l in chat.summary(seen, TODAY, assets).splitlines() if l.startswith("Patrimônio"))
        self.assertIn(f"{chat._brl(ia['patrimonio']['patrimonio'])} = investido", row)
        return ia, p

    def test_corrigido_com_os_bens_da_casa(self):
        ia, p = self.check(data(corrigir=True, bens=True), HOME)
        self.assertAlmostEqual(p["bens"] - HOME["hoje"], sum(i["valor_hoje"] for i in ia["investimentos"] if i["tipo"] == "bens"), delta=0.02)

    def test_somar_os_bens_desligado(self):
        ia, _p = self.check(data(corrigir=True, bens=False), HOME)
        self.assertNotIn("bens_da_casa", ia["patrimonio"])

    def test_sem_corrigir(self):
        ia, _ = self.check(data(corrigir=False, bens=True), HOME)
        self.assertEqual({i["id"]: i["valor_hoje"] for i in ia["investimentos"]}["a"], 10000)

    def test_inventaria_sem_resposta(self):
        self.check(data(corrigir=True, bens=True), {"ok": False, "motivo": "O InventarIA não respondeu."})

    def test_o_caixa_da_ia_e_o_da_tela(self):
        """O saldo de hoje e o que entrou e saiu no mês (o placar do Caixa) são os da Conversa."""
        d = data(corrigir=True)
        d["lancamentos"] = [
            {"id": "l1", "tipo": "receita", "descricao": "Salário", "valor": 8000, "data": "2026-11-01", "pago": True, "conta": "k-verde", "categoria": "c-salario"},
            {"id": "l2", "tipo": "despesa", "descricao": "Mercado", "valor": 412.35, "data": "2026-11-01", "pago": True, "conta": "k-verde", "categoria": "c-mercado"},
            {"id": "l3", "tipo": "despesa", "descricao": "Aluguel", "valor": 2500, "data": "2026-11-10", "pago": False, "conta": "k-verde", "categoria": "c-moradia"},
            {"id": "l4", "tipo": "despesa", "descricao": "Luz", "valor": 230.5, "data": "2026-10-28", "pago": False, "conta": "k-verde", "categoria": "c-contas"},
            {"id": "l5", "tipo": "despesa", "descricao": "Farmácia", "valor": 89.9, "data": "2026-10-20", "pago": True, "conta": "k-verde", "categoria": "c-saude"},
            {"id": "l6", "tipo": "receita", "descricao": "Freela", "valor": 1200, "data": "2026-11-20", "pago": False, "conta": "k-verde", "categoria": "c-freelance"},
            {"id": "l7", "tipo": "despesa", "descricao": "Ajuste", "valor": 50, "data": "2026-10-15", "pago": True, "ajuste": True, "conta": "k-verde"},
        ]
        seen = self.open_with(d)
        screen = self.js("(() => { const r = T.monthSummary(T.ymToday()); return { saldo: T.cashBalance(), entrou: r.entrou, saiu: r.saiu, aEntrar: r.aEntrar, aSair: r.aSair }; })()")
        cx = calc.box(seen, TODAY)
        self.assertAlmostEqual(cx["saldo"], screen["saldo"], delta=0.006)
        self.assertAlmostEqual(cx["entrou_mes"], screen["entrou"], delta=0.006)
        self.assertAlmostEqual(cx["saiu_mes"], screen["saiu"], delta=0.006)
        self.assertAlmostEqual(cx["a_receber_mes"], screen["aEntrar"], delta=0.006)
        self.assertAlmostEqual(cx["a_pagar_mes"], screen["aSair"], delta=0.006)
        text = chat.summary(seen, TODAY)
        self.assertIn(f"Caixa: saldo de hoje {chat._brl(screen['saldo'])}. Neste mês: entrou {chat._brl(screen['entrou'])}, saiu {chat._brl(screen['saiu'])}", text)


if __name__ == "__main__":
    unittest.main()
