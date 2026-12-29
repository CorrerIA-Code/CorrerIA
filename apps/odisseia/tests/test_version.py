"""A versão fica num lugar só (config.yaml): o servidor lê de lá e o CHANGELOG começa por ela."""
import os
import re
import unittest
from pathlib import Path

try:
    import yaml  # o GitHub instala; no computador, sem ele, fica só a conferência de cada linha
except ImportError:
    yaml = None

from tests.support import RAIZ, S


REPO = os.path.dirname(os.path.dirname(RAIZ))  # o repository.yaml é um só, o dos 8 apps


class TestVersao(unittest.TestCase):
    def test_versao_num_lugar_so(self):
        cfg = Path(os.path.join(RAIZ, "config.yaml")).read_text(encoding="utf-8")
        v = re.search(r'^version: "([\d.]+)"$', cfg, re.M).group(1)
        self.assertEqual(S.VERSAO, v)
        log = Path(os.path.join(RAIZ, "CHANGELOG.md")).read_text(encoding="utf-8")
        self.assertTrue(log.startswith(f"# Mudanças\n\n## {v}\n"), "o CHANGELOG começa pela versão do config.yaml")

    def test_o_link_abre_a_pasta_do_app(self):
        """A página que o Home Assistant abre na loja é a da pasta do app (o DOCS, o CHANGELOG e o config.yaml dele), como nos outros apps; o link do
        repositório continua o do repositório."""
        def url(*arq):
            with open(os.path.join(*arq), encoding="utf-8") as f:
                return re.search(r'^url: "([^"]+)"$', f.read(), re.M).group(1)
        repo, pasta = url(RAIZ, "config.yaml").split("/tree/main/")
        self.assertEqual(repo, url(REPO, "repository.yaml"))
        self.assertTrue(os.path.samefile(os.path.join(REPO, pasta, "config.yaml"), os.path.join(RAIZ, "config.yaml")), pasta)

    def test_config_e_um_yaml_que_o_home_assistant_le(self):
        """Um «: » solto na descrição quebrava o YAML e o Home Assistant pulava o app. Cada valor sem aspas não pode ter «: » nem « #»; com o PyYAML,
        o arquivo todo."""
        for arq in (os.path.join(RAIZ, "config.yaml"), os.path.join(REPO, "repository.yaml")):
            texto = Path(arq).read_text(encoding="utf-8")
            for n, linha in enumerate(texto.splitlines(), 1):
                m = re.match(r"^\s*[A-Za-z_]+:\s+(.+)$", linha)
                if m and not m.group(1).startswith(('"', "'")):
                    self.assertNotRegex(m.group(1), r": | #", f"{os.path.basename(arq)}, linha {n}: ponha o valor entre aspas")
            if yaml:
                d = yaml.safe_load(texto)
                self.assertIsInstance(d, dict)
                if arq.endswith("config.yaml"):
                    for k in ("name", "version", "slug", "description", "arch", "ingress", "ingress_port", "panel_icon", "url"):
                        self.assertIn(k, d)
                    self.assertEqual(d["slug"], "odisseia")
