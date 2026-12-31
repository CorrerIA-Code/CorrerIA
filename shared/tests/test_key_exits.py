"""O tools/key_exits.py: uma chave que sai para um serviço de fora sem passar pela lista dos domínios reprova, e um nome da lista que ninguém usa também."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import key_exits as K

NOBODY = {"keys": {}, "addresses": {}}
ASKS = """
def ask(key):
    req = urllib.request.Request("https://api.exemplo.com", headers={"Authorization": f"Bearer {key}"})
    with OPEN as r:
        return r.read()
"""
BARE, GUARDED = ASKS.replace("OPEN", "urllib.request.urlopen(req, timeout=5)"), ASKS.replace("OPEN", 'key_domains.open_with_key("tavily", req, 5)')
APART = """
class Bot:
    def __init__(self):
        self.open_ = urllib.request.urlopen

    def ask(self, key):
        with self.open_(self.request({"client_secret": key})) as r:
            return r.read()
"""
JS = 'import { fetchWithKey } from "../shared/key-domains.js";\nexport const ask = (key) => fetch("https://api.exemplo.com", { headers: { "X-Auth-Token": key } });\n'


def without_the_list(path, source):
    """O mesmo arquivo, com o pedido aberto direto."""
    if path.endswith(".py"):
        source = re.sub(r'functools\.partial\(key_domains\.open_with_key, "\w+"\)', "urllib.request.urlopen", source)
        source = re.sub(r'key_domains\.open_with_key\((?:"\w+"|service), ', "urllib.request.urlopen(", source)
        return re.sub(r'key_domains\.(?:to|is_allowed)\((?:"\w+"|service), ', "str(", source)
    return re.sub(r"(?<![\w.])to\(source, ", "String(", re.sub(r'fetchWithKey\((?:owner|"\w+"), ', "fetch(", source))


class TestKeyExits(unittest.TestCase):
    def test_the_code_of_today_passes(self):
        with open(os.path.join(K.ROOT, K.LIST), encoding="utf-8") as f:
            self.assertEqual(K.problems(K.files(), json.load(f)), [])

    def test_each_file_fails_without_the_list(self):
        guarded = {p: s for p, s in K.files().items() if K.is_guarded(p, s)}
        self.assertGreater(len(guarded), 35)
        for path, source in guarded.items():
            self.assertNotEqual(K.exits(path, without_the_list(path, source)), [], path)

    def test_a_key_that_goes_out_by_itself(self):
        self.assertEqual(K.exits("a.py", BARE), ["ask", ""])
        self.assertEqual(K.exits("a.py", GUARDED), [])
        self.assertEqual(K.exits("a.py", GUARDED + BARE.replace("def ask", "def other")), ["other"])  # um pedido certo não cobre o do lado
        self.assertEqual(K.exits("a.py", APART), [""])  # a chave entra numa função e sai por outra
        self.assertEqual(len(K.exits("a.js", JS)), 2)  # trazer a lista e não usar não vale
        self.assertEqual(K.exits("a.js", JS.replace('=> fetch(', '=> fetchWithKey("football_data", ')), [])
        self.assertIn("a.py (ask): uma chave sai sem passar", K.problems({"a.py": BARE}, NOBODY, {})[0])

    def test_what_stays_at_home_is_not_a_key_going_out(self):
        self.assertEqual(K.exits("a.py", BARE.replace('"https://api.exemplo.com"', "settings.HA_API + path")), [])
        self.assertEqual(K.exits("a.py", BARE.replace("headers={", 'headers={"X-App": "GerencIA", ')), [])
        self.assertEqual(K.exits("a.py", BARE.replace('"Authorization": f"Bearer {key}"', '"Accept": "text/html"')), [])

    def test_a_name_that_nobody_uses(self):
        known = {"keys": {"tavily": {}, "nenhum": {}}, "addresses": {"viacep": "viacep.com.br"}}
        self.assertEqual(K.problems({"a.py": GUARDED}, known, {}), [f"{K.LIST}: ninguém usa a chave de nenhum", f"{K.LIST}: ninguém usa o endereço viacep"])

    def test_the_exceptions_say_why_and_leave_when_they_are_over(self):
        self.assertTrue(all(len(why) > 20 for why in K.EXEMPT.values()))
        self.assertEqual(K.problems({"a.py": BARE}, NOBODY, {"a.py": "o endereço é o que a pessoa escreveu"}), [])
        self.assertIn("não leva mais nenhuma chave", K.problems({"a.py": GUARDED}, NOBODY, {"a.py": "x"})[0])


if __name__ == "__main__":
    unittest.main()
