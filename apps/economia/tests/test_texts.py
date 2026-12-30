"""O que a tela diz quando algo falha. As frases da falta de conexão, do Home Assistant e da IA são as dos 8 apps, o código do erro e o texto do
programa ou do serviço (quase sempre em inglês) ficam no Registro, e os nomes dos botões são os da família."""
import ast
import collections
import os
import re
import unittest
import unittest.mock
import urllib.error

import facade
from support import Scenario, clean, read_screen, server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")


def le(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


PAGE, SERVER = read_screen(), facade.source(os.path.join(ROOT, "app"))


def modules():
    """O caminho de cada arquivo do servidor, a partir do app/, sem as cópias de shared/."""
    for folder, inside, file_list in os.walk(APP):
        inside[:] = sorted(d for d in inside if d not in ("shared", "www", "__pycache__"))
        yield from (os.path.relpath(os.path.join(folder, x), APP).replace(os.sep, "/") for x in sorted(file_list) if x.endswith(".py"))


class OnScreen(unittest.TestCase):
    def test_as_frases_da_familia(self):
        S, folder, _ = server({})
        self.addCleanup(clean, folder)
        self.assertEqual((S.HA_MUTE, S.HA_REFUSED, S.AI_MUTE, S.AI_QUOTA), ("O Home Assistant não respondeu. Espere um pouco e tente de novo.",
                                                                                            "O Home Assistant recusou o pedido. Tente de novo.",
                                                                                            "A IA não respondeu. Tente de novo.",
                                                                                            "A IA chegou ao limite de uso por agora. Tente de novo mais tarde."))
        self.assertIn("""rede:[`Sem conexão com o ${ofHome().onde}.`, 'Tente de novo.'], app:['O EconomIA não respondeu.', 'Espere um pouco e tente de novo.']""", PAGE)
        self.assertIn("As chaves das Integrações não vão junto.", PAGE)
        self.assertIn("if (!ofHome().ha) $('zeroLista').textContent = 'do site';", PAGE, "o Começar do zero diz de quem é a lista")

    def test_os_textos_que_sairam(self):
        """«Não deu para…» virou «Não consegui…»; Remover, Tirar; «Voltar para esta versão?», Restaurar; o CorrerIA e o EconomIA.
        A da resposta da IA que o app não lê é a única com «Não deu para» (o texts.md da ui-writing)."""
        tree = ast.parse(SERVER)
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr)}
        server_value = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]
        page = [re.sub(r"(?:^|\s)//.*", "", x) for x in re.sub(r"/\*.*?\*/", "", PAGE, flags=re.S).split("\n")]
        self.assertGreater(min(len(server_value), len(page)), 5000)
        for name, texts in (("o servidor", server_value), ("a página", page)):
            for bad in (r"(?:^|['\">✗] ?)Não deu para (?!ler a resposta da IA\. Tente de novo\.)", r"(?:^|[>'\"])Remover(?:$|[<'\"])", r"Voltar para est[ae] (?:versão|backup)\?", r"\bpela CorrerIA(?! Code)"):
                self.assertEqual([x.strip()[:160] for x in texts if re.search(bad, x)], [], f"{name}: {bad}")

    def test_1_153_0_nenhum_ainda(self):
        """A skill textos, regra 9: nem na tela nem nas ferramentas do CorrerIA um «ainda» («Nenhuma lista ainda.»): o vazio e a
        espera dizem o que houve e o que fazer. Fica o do embeddings.py, igual nos apps, que o servidor troca pelo passo no CorrerIA."""
        found = []
        for name in modules():
            tree = ast.parse(le("app", name))
            docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr)}
            found += [f"{name}: {n.value.strip()[:160]}" for n in ast.walk(tree)
                      if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and re.search(r"\bainda\b", n.value, re.I)]
        self.assertEqual(found, ["ai/embeddings.py: O CorrerIA ainda não tem a chave do Gemini."])
        page = re.sub(r"/\*.*?\*/|<!--.*?-->", "", PAGE, flags=re.S).split("\n")
        self.assertGreater(len(page), 5000)
        self.assertEqual([x.strip()[:160] for x in page if re.search(r"\bainda\b", re.sub(r"(?:^|\s)//.*", "", x), re.I)], [])

    def test_o_texto_do_programa_nao_vai_para_a_tela(self):
        """Quem pega qualquer erro (Exception, OSError, o da rede) não põe o texto dele numa frase: só no log, no with_reason e no
        _ha_failed. Os passos de «Como foi testado» dizem só o código com que o site respondeu."""
        tree, rows = ast.parse(SERVER), SERVER.splitlines()
        log = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and (getattr(n.func, "id", "") or getattr(n.func, "attr", "")) in ("log", "with_reason", "_ha_failed", "QuotaError", "_store_bad"):
                log.update(id(x) for x in ast.walk(n))
        found = []
        for h in ast.walk(tree):
            if not isinstance(h, ast.ExceptHandler) or not h.name or not re.search(r"\b(?:Exception|OSError|URLError|HTTPError)\b", ast.unparse(h.type)):
                continue
            for n in ast.walk(h):
                if isinstance(n, ast.JoinedStr) and id(n) not in log:
                    for v in n.values:
                        t = ast.unparse(v.value) if isinstance(v, ast.FormattedValue) else ""
                        if re.search(rf"\b{h.name}\b", t) and t != f"{h.name}.code":
                            found.append(f"{n.lineno}: {rows[n.lineno - 1].strip()[:120]}")
        self.assertEqual(found, [])

    def test_um_nome_uma_funcao(self):
        """Duas funções com o mesmo nome: a de baixo toma o lugar da de cima, sem erro nenhum ao abrir."""
        file_list = list(modules())
        self.assertGreater(len(file_list), 60)
        for file in file_list:
            names = collections.Counter(n.name for n in ast.parse(le("app", file)).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
            self.assertEqual([n for n, q in names.items() if q > 1], [], file)
        names = collections.Counter(re.findall(r"^function ([\w$]+)\(", PAGE, re.M))
        self.assertEqual([n for n, q in names.items() if q > 1], [], "a página")


class InRecordLog(Scenario):
    def test_a_frase_na_tela_e_o_motivo_no_registro(self):
        S = self.S
        self.assertEqual(S.with_reason("Não consegui salvar.", "erro 500:\n  boom"), "Não consegui salvar.")
        self.assertEqual(self.log[-1], "Não consegui salvar. (erro 500: boom)", "numa linha só")
        S.with_reason("Não consegui salvar.", TimeoutError())
        self.assertEqual(self.log[-1], "Não consegui salvar. (TimeoutError)", "sem texto, o nome do erro")
        S.with_reason("Não consegui salvar.", "x" * 900)
        self.assertEqual(len(self.log[-1]), len("Não consegui salvar. ()") + 300)

    def test_o_home_assistant_fora_e_uma_linha(self):
        """O laço da lista pergunta a cada minuto: o mesmo motivo entra uma vez no Registro, e de novo só depois que ele voltar."""
        S = self.S
        outside = lambda: [m for m in self.log if m.startswith("Home Assistant: GET /states")]  # noqa: E731
        with unittest.mock.patch.object(S.urllib.request, "urlopen", side_effect=urllib.error.URLError("Connection refused")):
            for _ in range(3):
                with self.assertRaises(S.SearchError) as e:
                    S.ha_api("GET", "/states")
        self.assertEqual((str(e.exception), len(outside())), (S.HA_MUTE, 1), outside())
        self.assertIn("Connection refused", outside()[0])
        S.ha_api("GET", "/states")
        with unittest.mock.patch.object(S.urllib.request, "urlopen", side_effect=urllib.error.URLError("Connection refused")):
            with self.assertRaises(S.SearchError):
                S.ha_api("GET", "/states")
        self.assertEqual(len(outside()), 2, "voltou e caiu de novo: outra linha")

    def test_o_backup_sem_espaco(self):
        S = self.S
        os.makedirs(S.SHARE, exist_ok=True)
        with unittest.mock.patch.object(S, "share_ok", return_value=True), \
                unittest.mock.patch.object(S.os, "replace", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(S.SearchError) as e:
                S.create_backup()
        self.assertEqual(str(e.exception), "Não consegui criar o backup. Veja se há espaço livre no Home Assistant e tente de novo.")
        self.assertIn("No space left on device", self.log[-1])
        self.assertEqual([f for f in os.listdir(S.SHARE) if f.endswith(".tmp")], [], "a metade do .zip não fica na pasta")


class OnPage(unittest.TestCase):
    def test_nenhuma_funcao_com_o_nome_de_outra(self):
        """Numa página só, a segunda função com o mesmo nome fica no lugar da primeira, e uma tela sem nada a ver quebra."""
        names = collections.Counter(re.findall(r"^(?:async )?function (\w+)\(", PAGE, re.M))
        self.assertGreater(len(names), 500)
        self.assertEqual([n for n, k in names.items() if k > 1], [])

    def test_as_chaves_dos_servicos_ficam_no_mais_fontes_de_preco(self):
        """O cartão nasce fechado; quem manda até ele diz o nome."""
        self.assertIn('<section class="panel settings" aria-labelledby="h-fontes" data-inicio-fechado>', PAGE)
        for sentence in re.findall(r'"[^"\n]*(?:chave do|App ID|App Key|API de afiliados|ligue o Instagram)[^"\n]*Integrações[^"\n]*"', SERVER):
            self.assertIn("Integrações › Mais fontes de preço", sentence)


if __name__ == "__main__":
    unittest.main()
