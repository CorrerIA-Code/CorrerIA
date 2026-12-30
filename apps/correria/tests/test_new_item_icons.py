"""O ícone de cada coisa que os apps da família criam pelo Adicionar (os `ic` dos `novos` de cada correria.json) existe no IC da tela; sem ele, o
menu mostra o ícone do app no lugar. E o ícone do título de cada tela."""
import re
import unittest

from tests.base import screen_source

# os ícones que os apps mandam hoje (InventarIA 1.141.0, com o Item à venda («tag»); O App do computador («monitor»), GerencIA 1.121.0, ResolvIA
# 2.128.0 (a Lista), CronologIA 1.151.0, MemorIA 1.74.0, EconomIA 1.79.0, OdisseIA)
OF_APPS = ("package", "car", "droplet", "door-open", "receipt", "banknote", "piggy-bank", "trending-up", "repeat", "landmark",
            "gift", "target", "list-checks", "list-plus", "notebook-text", "notebook", "tag", "shopping-cart", "calendar-plus", "pill", "spray-can",
            "wrench", "film", "tv", "gamepad", "book-open", "monitor",
            "heart", "thumbs-down")  # CorrerIA 1.138.0: a Marca ou produto amado e o odiado do InventarIA


class NewIcons(unittest.TestCase):
    def test_cada_icone_existe(self):
        js = screen_source()
        ic = js[js.index("const IC = {"):js.index("};", js.index("const IC = {"))]
        keys = set(re.findall(r"^\s+'?([a-z0-9-]+)'?\s*:", ic, re.M)) | set(re.findall(r"IC\['([a-z0-9-]+)'\]\s*=", js))
        still_missing = [n for n in OF_APPS if n not in keys]
        self.assertEqual(still_missing, [], "os ícones que faltam no IC")

    def test_o_titulo_de_toda_tela_tem_icone(self):
        """O Relatório trocou de nome na 1.139.0 e ficou sem o ícone do título."""
        js = screen_source()
        with_ = set(re.findall(r"'([^']+)'|\b([^\W\d]\w*):", re.search(r"const SCREEN_ICON = \{(.*?)\};", js).group(1)))
        with_ = {a or b for a, b in with_}
        title_list = {t for x in re.findall(r"\bscreenTop\(([^,\n]*),", js) for t in re.findall(r"'([^']+)'", x)} | set(re.findall(r"\bscreenTitle\('([^']+)'\)", js))
        self.assertGreaterEqual(title_list, {"Conversa", "Mais", "Relatório", "Sobre", "Roteiros", "Rondas", "Nova ronda", "Gráficos"})
        self.assertEqual(sorted(title_list - with_), [], "as telas sem o ícone no título")


if __name__ == "__main__":
    unittest.main()
