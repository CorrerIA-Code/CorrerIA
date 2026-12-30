"""Ler com IA: a lista por foto ou mensagem colada (read_list, reading_starts), o Falar (origem "fala"), os cupons do
app (read_coupons), o encarte mandado pelo morador (flyer_starts → ofertas.json) e o encarte do site da loja
(read_flyer: PDF, imagem, página com imagens, só texto, vencido). As fotos ficam na pasta de mídia só durante a
leitura e vão como media-source."""
import base64
import os
import time

from unittest import mock

from support import Scenario, category
from fake_ha import Err

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\0" * 64


def data_url(datum, kind="image/png"):
    return f"data:{kind};base64," + base64.b64encode(datum).decode()


class ReadList(Scenario):
    def read(self, datum):
        job = self.S.reading_starts(datum)
        self.assertTrue(job)
        return self.waits(lambda: self.S.READINGS[job] if self.S.READINGS[job]["status"] != "lendo" else None, msg="a leitura não terminou")

    def test_mensagem_colada(self):
        ha = self.ha
        self.config(lista=[{"produto": "Leite integral 1 L"}, {"produto": "Café Pilão 500 g"}])
        ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "leite integral 1 l", "quantidade": "2"}, {"produto": "Detergente Ypê", "obs": "neutro"},
                                               {"produto": "Detergente Ypê"}, {"produto": "x"}, "lixo", {"quantidade": "3"}]})
        r = self.read({"texto": "Amor, compra 2 leites integrais e detergente Ypê neutro. Bjs"})
        self.assertEqual(r["status"], "pronto")
        self.assertEqual(r["itens"], [{"produto": "Leite integral 1 L", "ja_na_lista": True, "quantidade": "2"},
                                      {"produto": "Detergente Ypê", "ja_na_lista": False, "obs": "neutro"}],
                         "o nome que já está na lista, sem repetidos e sem lixo")
        body = ha.ai_calls[-1]
        self.assertEqual(body["task_name"], "EconomIA: Ler a lista de uma foto ou mensagem")
        self.assertNotIn("attachments", body)
        self.assertIn('"""Amor, compra 2 leites integrais', body["instructions"])
        self.assertIn("Itens que já estão na lista: Leite integral 1 L; Café Pilão 500 g", body["instructions"])
        self.assertIn("provavelmente pelo WhatsApp", body["instructions"])

    def test_a_mensagem_comprida_e_lida_ate_o_fim(self):
        S, ha, asked = self.S, self.ha, []
        self.config(lista=[])

        def answer(body):
            names = [line for line in body["instructions"].splitlines() if line.lstrip('"').startswith("Produto Lume")]
            asked.append(len(names))
            return {"itens": [{"produto": n.strip('"')} for n in names]}
        ha.ai_answers("foto ou mensagem", answer)
        r = self.read({"texto": "\n".join(f"Produto Lume {i}" for i in range(200))})
        self.assertEqual((asked, len(r["itens"]), r["itens"][-1]["produto"], r["partes"]), ([80, 80, 40], 200, "Produto Lume 199", [3, 3]))
        self.assertNotIn("resto", r)
        self.assertEqual(S.text_parts("palavra " * 1_000)[0].split()[-1], "palavra", "uma linha enorme é cortada entre palavras")
        self.assertEqual(" ".join(S.text_parts("palavra " * 1_000)).split(), ["palavra"] * 1_000)

    def test_se_a_ia_para_no_meio_o_resto_fica_para_depois(self):
        S, asked = self.S, []
        self.config(lista=[])

        def ask(name, instructions, usage_info=None, files=None, prefix=None):
            asked.append(len(files or []))
            if len(asked) == 2:
                raise S.SearchError("A IA não respondeu.")
            return {"itens": [{"produto": f"Item lido {len(asked)}"}], "cupons": [{"loja": "Lume", "beneficio": f"{len(asked)}0% em café"}]}
        with mock.patch.object(S, "call_ai_task", ask):
            r = self.read({"imagens": [data_url(PNG)] * 14})
            self.assertEqual((r["status"], [i["produto"] for i in r["itens"]], r["resto"], r["falhou"]), ("pronto", ["Item lido 1"], {"fotos": 6, "texto": ""}, "A IA não respondeu."))
            asked.clear()
            r = self.read({"texto": "\n".join(f"Produto {i}" for i in range(100))})
            self.assertEqual((r["resto"]["fotos"], r["resto"]["texto"].splitlines()), (0, [f"Produto {i}" for i in range(80, 100)]))
            asked.clear()
            r = self.read({"imagens": [data_url(PNG)] * 14, "tipo": "cupons"})
            self.assertEqual((asked, len(r["cupons"]), r["resto"]["fotos"]), ([6, 6], 1, 6))
            asked.extend([0, 0, 0])
            r = self.read({"imagens": [data_url(PNG)] * 14, "tipo": "cupons"})
            self.assertEqual((asked[-3:], len(r["cupons"])), ([6, 6, 2], 3), "14 prints: todos")

    def test_fotos_vao_como_anexo_e_sao_apagadas(self):
        S, ha = self.S, self.ha
        ha.task_ai("ai_task.claude", "Claude")
        self.config(ia={"fotos": "ai_task.claude"})
        folder = os.path.join(S.MEDIA, "economia")
        seen_items = {}

        def resp(body):
            seen_items["arquivos"] = sorted(os.listdir(folder))
            seen_items["anexos"] = body["attachments"]
            return {"itens": [{"produto": "Arroz 5 kg"}]}
        ha.ai_answers("foto ou mensagem", resp)
        r = self.read({"imagens": [data_url(PNG), data_url(JPG, "image/jpeg"), "data:text/html;base64,PGI+", "não é imagem",
                                  data_url(b"", "image/png")]})
        self.assertEqual(r["itens"], [{"produto": "Arroz 5 kg", "ja_na_lista": False}])
        self.assertEqual(len(seen_items["arquivos"]), 2, "só as imagens de verdade")
        self.assertEqual([a["media_content_type"] for a in seen_items["anexos"]], ["image/png", "image/jpeg"])
        self.assertTrue(all(a["media_content_id"].startswith("media-source://media_source/local/economia/lista-") for a in seen_items["anexos"]))
        self.assertEqual(ha.ai_calls[-1]["entity_id"], "ai_task.claude", "a IA de fotos")
        self.assertIn("2 imagem(ns) em anexo", ha.ai_calls[-1]["instructions"])
        self.assertEqual(os.listdir(folder), [], "as fotos saem da pasta de mídia depois da leitura")

    def test_fala_e_erros(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("lista de compras falada", {"itens": [{"produto": "Leite integral", "quantidade": "dois"}]})
        r = self.read({"texto": "compra dois leites integrais", "origem": "fala"})
        self.assertEqual(r["itens"], [{"produto": "Leite integral", "ja_na_lista": False, "quantidade": "dois"}])
        self.assertEqual(ha.ai_calls[-1]["task_name"], "EconomIA: Ler a lista de compras falada")
        self.assertIn("a fala para texto do Home Assistant transcreveu", ha.ai_calls[-1]["instructions"])
        self.assertEqual(S.usage_summary()["hoje"]["tipos"], {"fala": 1})
        ha.ai_answers("foto ou mensagem", Err(400, "attachments are not supported"), times=1)
        r = self.read({"imagens": [data_url(PNG)]})
        self.assertEqual((r["status"], r["erro"]), ("erro", "A IA escolhida no Home Assistant não lê imagens. Use uma que leia, como a Anthropic, "
                                                             "ou cole o texto da mensagem."))
        ha.ai_answers("foto ou mensagem", "Não vejo itens.", times=1)
        r = self.read({"texto": "oi"})
        self.assertEqual(r["status"], "erro")
        self.assertIn("Não deu para ler a resposta da IA. Tente de novo.", r["erro"])
        self.assertIsNone(S.reading_starts({"texto": "   "}), "sem foto e sem texto: nada")
        self.assertIsNone(S.reading_starts({"imagens": ["data:image/png;base64,"]}))

    def test_guarda_so_as_ultimas_leituras(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("foto ou mensagem", {"itens": []})
        for i in range(25):
            S.READINGS[f"0000{i:02d}-x"] = {"status": "pronto", "itens": [], "erro": None}
        r = self.read({"texto": "nada"})
        self.assertEqual(r["itens"], [])
        self.assertLessEqual(len(S.READINGS), 21)


class ReadingEdges(Scenario):
    """A pasta de mídia que não dá para usar, o erro inesperado ao ler (lista e encarte) e fotos que não são base64."""

    def wait_job(self, job):
        return self.waits(lambda: self.S.READINGS[job] if self.S.READINGS[job]["status"] != "lendo" else None, msg="a leitura não terminou")

    def test_pasta_de_midia_que_nao_da_para_usar(self):
        S = self.S
        self.config()
        file = os.path.join(S.DATA, "nao-e-pasta")
        open(file, "w").close()
        S.MEDIA = file
        r = self.wait_job(S.reading_starts({"imagens": [data_url(PNG)]}))
        self.assertEqual((r["status"], r["erro"]), ("erro", S.MEDIA_EXCLUDED))
        self.assertEqual(self.ha.ai_calls, [], "nem chega à IA")

    def test_erro_inesperado_ao_ler(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "Leite integral"}]})
        S.clipped_text = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("texto quebrou"))
        r = self.wait_job(S.reading_starts({"texto": "leite"}))
        self.assertEqual((r["status"], r["erro"]), ("erro", "A leitura falhou. Tente de novo."))
        self.assertIn("A leitura falhou. Tente de novo. (texto quebrou)", self.log, "1.144.0: o texto do programa só no Registro")

    def test_erro_inesperado_no_encarte(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": [{"produto": "Café", "preco": 9}]})
        S.blend_result = lambda *a, **k: (_ for _ in ()).throw(KeyError("lista"))
        r = self.wait_job(S.flyer_starts({"imagens": [data_url(JPG, "image/jpeg")], "loja": "Mercado Sol"}))
        self.assertEqual((r["status"], r["erro"]), ("erro", "A leitura falhou. Tente de novo."))
        folder, end = os.path.join(S.MEDIA, "economia"), time.time() + 3
        while os.listdir(folder) and time.time() < end:  # o finally apaga logo depois de marcar o erro
            time.sleep(0.02)
        self.assertEqual(os.listdir(folder), [], "a foto é apagada mesmo assim")

    def test_guarda_so_os_ultimos_encartes(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": []})
        for i in range(25):
            S.READINGS[f"0000{i:02d}-x"] = {"status": "pronto", "itens": [], "erro": None}
        self.wait_job(S.flyer_starts({"imagens": [data_url(JPG, "image/jpeg")], "loja": "Mercado Sol"}))
        self.assertLessEqual(len(S.READINGS), 21)
        self.assertNotIn("000000-x", S.READINGS, "as mais antigas saem")

    def test_depois_da_meia_noite_a_leitura_que_roda_fica(self):
        """A revisão: o id começa pela hora (HHMMSS), que volta a 000000 à meia-noite; cortar pelo id em ordem tirava a
        leitura que acabou de começar. Agora saem as que chegaram antes."""
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": []})
        for i in range(20):
            S.READINGS[f"2359{i:02d}-aaaaaa"] = {"status": "pronto", "itens": [], "erro": None}
        S.READINGS["000001-bbbbbb"] = {"status": "lendo", "itens": [], "erro": None}  # começou depois da meia-noite
        self.wait_job(S.flyer_starts({"imagens": [data_url(JPG, "image/jpeg")], "loja": "Mercado Sol"}))
        self.assertIn("000001-bbbbbb", S.READINGS, "a que ainda roda fica")
        self.assertNotIn("235900-aaaaaa", S.READINGS, "sai a que chegou primeiro")

    def test_fotos_que_nao_sao_base64(self):
        S = self.S
        self.config()
        bad = ["data:image/png;base64,abc", "data:image/gif;base64," + base64.b64encode(PNG).decode(), "http://x/foto.png"]
        self.assertIsNone(S.reading_starts({"imagens": bad}))
        self.assertIsNone(S.flyer_starts({"imagens": bad, "loja": "Mercado Sol"}))


class Coupons(Scenario):
    def test_cupons_do_app(self):
        S, ha = self.S, self.ha
        self.config()
        self.offers({"categorias": [category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 1.0)])]})
        ha.ai_answers("cupons de desconto", {"cupons": [
            {"loja": "farmácia azul", "codigo": None, "beneficio": "20% em Colgate", "condicao": "Ativado no app", "valido_ate": "2026-11-30", "produto": "Colgate"},
            {"loja": "Farmácia Azul", "beneficio": "20% em Colgate"}, {"loja": "Outra", "beneficio": "R$ 10 acima de R$ 80", "valido_ate": "30/11"},
            {"loja": "Sem benefício"}]})
        job = S.reading_starts({"tipo": "cupons", "imagens": [data_url(PNG)], "texto": "ignorado"})
        r = self.waits(lambda: S.READINGS[job] if S.READINGS[job]["status"] != "lendo" else None)
        self.assertEqual(r["cupons"], [
            {"loja": "farmácia azul", "beneficio": "20% em Colgate", "rede": "farm-farmacia-azul", "condicao": "Ativado no app", "produto": "Colgate", "valido_ate": "2026-11-30"},
            {"loja": "Outra", "beneficio": "R$ 10 acima de R$ 80", "rede": None}], "repetido e sem benefício saem; data fora do formato também")
        self.assertIn("Lojas que o morador acompanha: Farmácia Azul", ha.ai_calls[-1]["instructions"])
        self.assertEqual(S.usage_summary()["hoje"]["tipos"], {"cupons": 1})
        self.assertIsNone(S.reading_starts({"tipo": "cupons", "texto": "só texto não vale para cupons"}))


class ResidentFlyer(Scenario):
    def test_fotos_do_encarte_entram_no_resultado(self):
        S, ha = self.S, self.ha
        self.config(lista=[{"produto": "Café Pilão 500 g"}, {"produto": "Leite"}])
        self.offers({"categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)])],
                      "lista": [{"produto": "Leite", "precos": {"merc-mercado-sol": 4.89}}]})
        ha.ai_answers(("Ler os encartes", "Mercado Solaris"), {"validade": "2099-01-10", "ofertas": [
            {"produto": "Café Pilão 500 g", "preco": 15.98, "tamanho": {"quantidade": 500, "unidade": "g"}, "tags": ["cafe"]},
            {"produto": "Picanha kg", "preco": 59.9, "unidade": "kg", "tipo": "clube", "condicao": "clube"}],
            "lista": [{"item": 1, "base": {"quantidade": 500, "unidade": "g"}, "precos": [{"preco": 15.98}]}]})
        job = S.flyer_starts({"imagens": [data_url(JPG, "image/jpeg")], "loja": "Mercado Solaris", "categoria": "online"})
        r = self.waits(lambda: S.READINGS[job] if S.READINGS[job]["status"] != "lendo" else None)
        self.assertEqual(r["status"], "pronto")
        self.assertEqual((r["loja"], r["ofertas"], r["precos"]), ("Mercado Solaris", 2, ["Café Pilão 500 g"]))
        self.assertEqual(r["itens"], [{"produto": "Café Pilão 500 g", "preco": 15.98}, {"produto": "Picanha kg", "preco": 59.9}])
        self.assertIn("fotos ou prints do encarte, do app ou da gôndola, mandados pelo morador", ha.ai_calls[-1]["instructions"])
        of = S.read_json(S.OFFERS)
        market = next(c for c in of["categorias"] if c["id"] == "mercados")
        self.assertEqual(sorted(r["nome"] for r in market["redes"]), ["Mercado Sol", "Mercado Solaris"], "online vira mercados")
        store = next(l for l in market["lojas"] if l["rede"] == "merc-mercado-solaris")
        self.assertEqual(store["fontes"], ["Encarte"])
        offer = next(o for o in market["ofertas"] if o["produto"] == "Café Pilão 500 g")
        self.assertEqual((offer["tipo"], offer["encarte"], offer["valido_ate"], offer["fonte"]), ("encarte", True, "2099-01-10", None))
        item_list = {i["produto"]: i for i in of["lista"]}
        self.assertEqual(item_list["Café Pilão 500 g"]["precos"], {"merc-mercado-solaris": 15.98})
        self.assertEqual(item_list["Leite"]["precos"], {"merc-mercado-sol": 4.89}, "o que já estava fica")
        self.assertIsNone(S.flyer_starts({"imagens": [data_url(PNG)]}), "sem a loja: não lê")
        self.assertIsNone(S.flyer_starts({"loja": "X", "imagens": []}))

    def test_erro_na_leitura(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Ler os encartes", Err(429, "quota"))
        job = S.flyer_starts({"imagens": [data_url(PNG)], "loja": "Mercado Sol"})
        r = self.waits(lambda: S.READINGS[job] if S.READINGS[job]["status"] != "lendo" else None)
        self.assertEqual(r["status"], "erro")
        self.assertIn("A IA chegou ao limite de uso por agora. Tente de novo mais tarde.", r["erro"])
        self.assertIsNone(S.read_json(S.OFFERS), "nada gravado")


class SiteFlyer(Scenario):
    def store(self, full_path, cat="mercados"):
        return {"nome": "Mercado do Bairro", "site": self.stores.base + full_path, "categoria": cat}

    def test_pagina_com_imagens(self):
        S, ha, lj = self.S, self.ha, self.stores
        self.config(lista=[{"produto": "Arroz 5 kg"}])
        big = b"\xff\xd8" + b"\1" * 50000
        lj.pages["/mb/ofertas"] = (200, """<html><head><style>.x{}</style><script>var a=1</script></head><body>
            <h1>Ofertas &amp; promoções</h1><img src="/mb/favicon.png"><img srcset="/mb/p1.jpg 1x, /mb/p1-2x.jpg 2x">
            <a href="/mb/encarte.pdf">Encarte em PDF</a><img src="data:image/png;base64,AAA"><img src="/mb/p1.jpg">
            <img src="https://static.wixstatic.com/media/abc_123~mv2.jpg/v1/fill/w_300/abc.jpg"></body></html>""", "text/html")
        lj.pages["/mb/p1.jpg"] = (200, big, "image/jpeg")
        lj.pages["/mb/p1-2x.jpg"] = (200, b"\xff\xd8pequena", "image/jpeg")
        lj.pages["/mb/encarte.pdf"] = (200, b"%PDF-1.4 x", "application/pdf")
        self.assertEqual(S.flyer_candidates(lj.pages["/mb/ofertas"][1], lj.base + "/mb/ofertas"),
                         [lj.base + "/mb/p1.jpg", lj.base + "/mb/p1-2x.jpg", lj.base + "/mb/encarte.pdf",
                          "https://static.wixstatic.com/media/abc_123~mv2.jpg/v1/fit/w_1600,h_3200,q_85/encarte.jpg"],
                         "sem ícone, sem data:, sem repetido; Wix em 1600 px")
        wix = "https://static.wixstatic.com/media/def_456~mv2.png"
        html_wix = (f'<img src="{wix}/v1/fill/w_400,h_600,al_c,q_80,enc_auto/def.png" '
                    f'srcset="{wix}/v1/fill/w_400,h_600,al_c/def.png 1x, {wix}/v1/fill/w_800,h_1200,al_c/def.png 2x">'
                    '<img srcset="/mb/a.jpg 480w,/mb/b.jpg 960w">')
        self.assertEqual(S.flyer_candidates(html_wix, lj.base + "/mb/ofertas"),
                         [wix + "/v1/fit/w_1600,h_3200,q_85/encarte.jpg", lj.base + "/mb/a.jpg", lj.base + "/mb/b.jpg"],
                         "o endereço do Wix com vírgulas não vira pedaços; srcset sem espaço depois da vírgula também separa")
        self.assertEqual(S.flyer_candidates(html_wix.replace("/v1/", "/v2/"), lj.base)[0], wix + "/v2/fit/w_1600,h_3200,q_85/encarte.jpg", "a versão é a da própria página")
        self.assertEqual(S.flyer_candidates(f'<img src="{wix}">', lj.base), [wix], "sem versão na página, a foto original")
        pag_text = S.page_text(lj.pages["/mb/ofertas"][1])
        self.assertTrue(pag_text.startswith("Ofertas & promoções Encarte em PDF"), pag_text)
        ha.ai_answers("Ler os encartes", {"validade": None, "ofertas": [{"produto": "Arroz Tio João 5 kg", "preco": 24.9, "preco_normal": 29.9}],
                                   "lista": [{"item": 1, "precos": [{"preco": 24.9}]}]})
        cat, partial = S.read_flyer(self.store("/mb/ofertas"), S.load_config())
        attachments = ha.ai_calls[-1]["attachments"]
        self.assertEqual([a["media_content_type"] for a in attachments], ["image/jpeg", "application/pdf"], "a miniatura e o Wix (fora do ar) ficam de fora")
        self.assertIn('do site da loja "Mercado do Bairro"', ha.ai_calls[-1]["instructions"])
        self.assertIn("Texto da página: \"\"\"Ofertas & promoções", ha.ai_calls[-1]["instructions"])
        self.assertEqual(cat["ofertas"][0]["tipo"], "promo")
        self.assertEqual(cat["lojas"][0]["fontes"], ["Site", "Encarte"])
        self.assertEqual(partial["Arroz 5 kg"]["precos"], {"merc-mercado-do-bairro": 24.9})
        self.assertEqual(partial["Arroz 5 kg"]["links"], {"merc-mercado-do-bairro": lj.base + "/mb/ofertas"})

    def test_pdf_imagem_texto_e_erros(self):
        S, ha, lj = self.S, self.ha, self.stores
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": []})
        lj.pages["/mb/encarte"] = (200, b"%PDF-1.7 tudo", "application/octet-stream")
        S.read_flyer(self.store("/mb/encarte"), {})
        self.assertEqual([a["media_content_type"] for a in ha.ai_calls[-1]["attachments"]], ["application/pdf"])
        lj.pages["/mb/encarte.png"] = (200, PNG, "image/png")
        S.read_flyer(self.store("/mb/encarte.png"), {})
        self.assertEqual([a["media_content_type"] for a in ha.ai_calls[-1]["attachments"]], ["image/png"])
        lj.pages["/mb/texto"] = (200, "<p>" + "Leite integral R$ 4,99. " * 20 + "</p>", "text/html")
        S.read_flyer(self.store("/mb/texto"), {})
        self.assertNotIn("attachments", ha.ai_calls[-1], "só o texto da página")
        self.assertIn("o texto da página de ofertas", ha.ai_calls[-1]["instructions"])
        lj.pages["/mb/vazia"] = (200, "<p>Em breve</p>", "text/html")
        n = len(ha.ai_calls)
        with self.assertRaisesRegex(S.SearchError, "não achei encarte nem ofertas no site"):
            S.read_flyer(self.store("/mb/vazia"), {})
        with self.assertRaisesRegex(S.SearchError, "^não consegui abrir o site$"):
            S.read_flyer(self.store("/mb/nao-existe"), {})
        self.assertTrue(any("HTTP Error 404" in str(m) for m in self.log), "1.144.0: o porquê, em inglês, só no Registro")
        self.assertEqual(len(ha.ai_calls), n, "sem encarte: não gasta IA")
        ha.ai_rules.clear()
        ha.ai_answers("Ler os encartes", {"validade": "2020-01-01", "ofertas": [{"produto": "Café", "preco": 9}]})
        with self.assertRaisesRegex(S.SearchError, "o encarte do site é antigo: venceu em 01/01/2020"):
            S.read_flyer(self.store("/mb/encarte"), {})

    def test_robots_e_ai_input_do_site(self):
        """A revisão (AGENTS.md: respeitar o robots.txt e o Content-Signal: ai-input=no): o encarte do site vai para a IA, então
        o site precisa deixar, e o servidor das imagens também; um endereço que não é da internet (file:) fica de fora."""
        S, ha, lj = self.S, self.ha, self.stores
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": []})
        text = "<p>" + "Leite integral R$ 4,99. " * 20 + "</p>"
        lj.pages["/bloq/robots.txt"] = (200, "User-agent: *\nDisallow: /ofertas\n", "text/plain")
        lj.pages["/bloq/ofertas"] = (200, text, "text/html")
        lj.pages["/semia/robots.txt"] = (200, "User-agent: *\nContent-Signal: search=yes, ai-input=no\nAllow: /\n", "text/plain")
        lj.pages["/semia/ofertas"] = (200, text, "text/html")
        n = len(ha.ai_calls)
        with self.assertRaisesRegex(S.SearchError, "^o site não deixa o EconomIA ler os preços$"):
            S.read_flyer(self.store("/bloq/ofertas"), {})
        with self.assertRaisesRegex(S.SearchError, r"ai-input=no"):
            S.read_flyer(self.store("/semia/ofertas"), {})
        self.assertEqual(len(ha.ai_calls), n, "nada foi para a IA")
        self.assertEqual(lj.requests_of("/bloq/ofertas") + lj.requests_of("/semia/ofertas"), [], "as páginas nem foram abertas")
        big = b"\xff\xd8" + b"\1" * 50000
        lj.pages["/mb/fotos"] = (200, '<img src="/fotos/a.jpg"><img src="file:///config/encarte.jpg"><img src="/mb/b.jpg">', "text/html")
        lj.pages["/fotos/robots.txt"] = (200, "User-agent: *\nDisallow: /\n", "text/plain")
        lj.pages["/fotos/a.jpg"] = (200, big, "image/jpeg")
        lj.pages["/mb/b.jpg"] = (200, big, "image/jpeg")
        self.assertNotIn("file:///config/encarte.jpg", S.flyer_candidates(lj.pages["/mb/fotos"][1], lj.base + "/mb/fotos"))
        S.read_flyer(self.store("/mb/fotos"), {})
        self.assertEqual(len(ha.ai_calls[-1]["attachments"]), 1, "só a imagem do servidor que deixa")
        self.assertEqual(lj.requests_of("/fotos/a.jpg"), [])

    def test_limites_de_arquivos_e_tamanho(self):
        S, ha, lj = self.S, self.ha, self.stores
        self.config()
        ha.ai_answers("Ler os encartes", {"ofertas": []})
        big = b"\xff\xd8" + b"\1" * 50000
        imgs = "".join(f'<img src="/mb/p{i}.jpg">' for i in range(8))
        pdfs = "".join(f'<a href="/mb/e{i}.pdf">PDF</a>' for i in range(3))
        lj.pages["/mb/muitas"] = (200, f"<html><body>{pdfs}{imgs}<img src='/mb/enorme.jpg'></body></html>", "text/html")
        for i in range(8):
            lj.pages[f"/mb/p{i}.jpg"] = (200, big, "image/jpeg")
        for i in range(3):
            lj.pages[f"/mb/e{i}.pdf"] = (200, b"%PDF-1.4 " + bytes([48 + i]), "application/pdf")
        S.read_flyer(self.store("/mb/muitas"), {})
        kinds = [a["media_content_type"] for a in ha.ai_calls[-1]["attachments"]]
        first = [a["media_content_type"] for a in ha.ai_calls[-2]["attachments"]]
        self.assertEqual((first, kinds), (["application/pdf"] * 3 + ["image/jpeg"] * 5, ["image/jpeg"] * 3), "os 11 arquivos, em dois pedidos")
        self.config(opcoes={"folheto_paginas": 5})
        cat, _ = S.read_flyer(self.store("/mb/muitas"), S.load_config())
        self.assertEqual((len(ha.ai_calls[-1]["attachments"]), cat["lojas"][0]["encarte_mais"]), (5, True), "o limite da casa, e a loja diz que há mais")
        lj.pages["/mb/gigante.pdf"] = (200, b"%PDF-1.4 " + b"0" * (3 * 1024 * 1024), "application/pdf")
        with self.assertRaisesRegex(S.SearchError, "^não consegui abrir o site$"):
            S.read_flyer(self.store("/mb/gigante.pdf"), {})
        self.assertTrue(any("gigante.pdf: arquivo grande demais" in str(m) for m in self.log), self.log)

    def test_juntar_encarte_a_categoria(self):
        S = self.S
        dest = category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)], offers=[{"id": "merc-mercado-sol-arroz", "rede": "merc-mercado-sol"}])
        new_one = category("mercados", [("merc-mercado-sol", "Mercado Sol", None, {"fontes": ["Encarte"], "folheto": "https://f/1", "folheto_ate": "2099-01-01"}),
                                      ("merc-solaris", "Solaris", None)],
                         offers=[{"id": "merc-mercado-sol-arroz", "rede": "merc-mercado-sol"}, {"id": "merc-solaris-cafe", "rede": "merc-solaris"}])
        S.merge_category(dest, new_one)
        self.assertEqual([r["id"] for r in dest["redes"]], ["merc-mercado-sol", "merc-solaris"])
        g = dest["lojas"][0]
        self.assertEqual((g["fontes"], g["folheto"], g["folheto_ate"], g["distancia_km"]), (["Encarte", "Mapa"], "https://f/1", "2099-01-01", 1.0))
        self.assertEqual([o["id"] for o in dest["ofertas"]], ["merc-mercado-sol-arroz", "merc-solaris-cafe"], "oferta repetida não entra")
