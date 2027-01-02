"""Os pedidos da página ao servidor: o que vai, o que volta e a frase de cada falha (getJson, sendJson e openJson, da web/api/server.js)."""
import json
import unittest

from page_functions import HAS_NODE, on_screen

CFG = {"lista": []}
ANSWER = "{ok: %s, status: %d, headers: {get: () => 'application/json'}, json: () => %s}"


def answer(status, body):
    return "Promise.resolve(" + ANSWER % (json.dumps(status < 400), status, "Promise.resolve(" + json.dumps(body) + ")" if body is not None else "Promise.reject(new SyntaxError('<'))") + ")"


def asks(call, reply):
    """O que a página faz com `call` quando o servidor responde `reply`: [o que foi, o que voltou ou a frase da falha]."""
    return on_screen({"cfg": CFG, "run": f"""() => {{ let sent; theirFetch = (u, o) => {{ sent = [u, o]; return {reply}; }};
        return ({call}).then((j) => j, (e) => 'falha: ' + errorMsg(e)).then((j) => [sent, j]); }}""".replace("() => {", "(() => {", 1) + ")()"})[0]


@unittest.skipUnless(HAS_NODE, "precisa do Node")
class PageRequests(unittest.TestCase):
    def test_what_goes(self):
        (url, sent), j = asks("sendJson('api/x', {a: 1}, 'Não deu.', {method: 'PUT', headers: {'X-Pagina': 'p'}})", answer(200, {"ok": True}))
        self.assertEqual((url, sent["method"], json.loads(sent["body"])), ("api/x", "PUT", {"a": 1}))
        self.assertEqual(sent["headers"], {"Content-Type": "application/json", "X-Pagina": "p"})
        self.assertEqual(j, {"ok": True})
        (url, sent), _ = asks("getJson('api/y', undefined, {priority: 'low'})", answer(200, {}))
        self.assertEqual((url, sent), ("api/y", {"cache": "no-store", "priority": "low"}))

    def test_the_sentence_of_each_failure(self):
        call = "sendJson('api/x', {}, 'Não consegui salvar. Tente de novo.')"
        self.assertEqual(asks(call, answer(400, {"erro": "CEP inválido."}))[1], "falha: CEP inválido.")
        self.assertEqual(asks(call, answer(500, {}))[1], "falha: Não consegui salvar. Tente de novo.")
        self.assertEqual(asks(call, answer(502, {}))[1], "falha: Não consegui salvar. Tente de novo.", "o app respondeu: não é a página do Home Assistant")
        self.assertEqual(asks(call, answer(413, None))[1], "falha: Não consegui salvar. Tente de novo.")
        for reply in (answer(502, None), "Promise.reject(new TypeError('Failed to fetch'))"):  # o texto em inglês do navegador nunca aparece
            said = asks(call, reply)[1]
            self.assertRegex(said, "^falha: (Sem conexão|O EconomIA não respondeu)")

    def test_without_a_sentence_the_refusal_comes_back(self):
        self.assertEqual(asks("sendJson('api/x', {})", answer(400, {"ok": False, "msg": "Chave recusada."}))[1], {"ok": False, "msg": "Chave recusada."})

    def test_a_card_that_opens(self):
        self.assertEqual(asks("openJson('api/x')", answer(200, {"a": 1}))[1], {"a": 1})
        self.assertEqual(asks("openJson('api/x')", answer(500, {"erro": "detalhe"}))[1], "falha: Não consegui abrir agora.")
        self.assertEqual(asks("openJson('api/x')", answer(503, {"erro": "Espere a tabela."}))[1], "falha: Espere a tabela.")

    def test_what_the_server_knows_is_kept_in_one_place(self):
        """Ao abrir, no fim de uma busca e no teste de uma loja: a mesma função, e o que não vem volta ao começo."""
        knows = {"comparacoes": {"a": 1}, "clubes": {"b": 1}, "buscas": {"c": 1}, "amados": {"d": 1}, "similares": {"e": 1}, "parecidos": {"f": 1}, "procurados": {"g": 1},
                 "precos_dia": {"h": 1}, "baixas": {"i": 1}, "sem_resposta": {"j": 1}, "pela_api": ["k"], "reclame_aqui": True, "carrinho": ["l"], "farmacia_popular": {"itens": {"m": 1}}}
        seen = "[COMP, BEN_CLUBS, SITE_SEARCHES, LOVED, SAVED_YES, SIMILAR_ONES, SEARCHED_ONES, DAY_PRICES, WRITE_OFFS, NO_ANSWER, VIA_THE_API, RECLAME_ON, CART_STORES, FP]"
        full, empty = on_screen({"cfg": CFG, "run": f"(() => {{ storeAnswers({json.dumps(knows)}); const full = {seen}; storeAnswers({{}}); return [full, {seen}]; }})()"})[0]
        self.assertEqual(full, list(knows.values()))
        self.assertEqual(empty, [{}] * 10 + [[], False, [], {"itens": {}, "ofertas": {}}])


if __name__ == "__main__":
    unittest.main()
