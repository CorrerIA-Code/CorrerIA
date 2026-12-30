"""Na tela: o cartão Telegram em Configurações › Integrações, do token à pessoa ligada. O servidor é o de verdade e o Telegram, de mentira;
CORRERIA_PRINTS=<pasta> guarda as fotos."""
import os

from tests.base import temp_folder
from tests.fake_telegram import ANA, TOKEN, FakeTelegram, message
from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_services import Services
from tests.test_screen_states import S
from integrations import telegram, telegram_account  # depois do servidor: é ele que diz as pastas dos testes
from services import telegram_inbox

CARD = "#telegram"


class Telegram(Services):
    def setUp(self):
        super().setUp()
        self.fake = FakeTelegram()
        self.addCleanup(self.fake.close)
        self.account = telegram_account.TelegramAccount(os.path.join(temp_folder(self), "telegram.json"), lambda: self.fake.url, lambda *a: None)
        self.put(S.context, "TELEGRAM", self.account)
        self.put(telegram_inbox, "INBOX", telegram_inbox.Inbox())
        self.addCleanup(self.clean)

    def clean(self):
        self.account.forget()
        S.save_config({"telegram_on": False})

    def shown(self, name, width):
        self.fits()
        self.pg.locator(CARD).scroll_into_view_if_needed()
        self.photo(f"telegram-{name}-{width}")

    def row(self, name):
        return self.pg.locator(f"{CARD} .connection", has=self.pg.locator("b", has_text=name))

    def test_from_the_token_to_the_first_person(self):
        for width, height, theme in SCREEN_LIST:
            with self.subTest(width=width):
                self.clean()
                self.integrations(width, height, theme)
                self.pg.wait_for_selector(f'{CARD} [data-a="telegram-toggle"][aria-checked="false"]')
                self.assertEqual(self.pg.locator(f"{CARD} .form-field").count(), 0, "desligado, só a chave")
                self.pg.click(f'{CARD} [data-a="telegram-toggle"]')
                self.notice("Telegram ligado")
                self.assertEqual(self.pg.eval_on_selector_all(f"{CARD} .yt-learn-more a", "l => l.map(a => a.href)"), ["https://t.me/BotFather"])
                self.assertEqual(self.pg.locator(f"{CARD} .connection").count(), 0, "sem o bot, não há a quem ligar")
                self.shown("token", width)
                self.pg.click(f'{CARD} [data-a="telegram-save"]')
                self.notice("Cole o token do bot.")
                self.pg.fill("#f-telegram-token", TOKEN[:-1] + "y")
                self.pg.click(f'{CARD} [data-a="telegram-save"]')
                self.notice(telegram.BAD_TOKEN)
                self.assertEqual(self.pg.input_value("#f-telegram-token"), TOKEN[:-1] + "y", "o que se colou fica, para conferir")
                self.pg.fill("#f-telegram-token", TOKEN)
                self.pg.click(f'{CARD} [data-a="telegram-save"]')
                self.notice("Bot do Telegram funcionando")
                self.assertEqual(self.pg.input_value("#f-telegram-token"), "")
                self.assertNotIn(TOKEN, self.pg.content())
                self.assertIn("Casa de Exemplo · @casa_exemplo_bot", self.text(f"{CARD} .status"))
                self.assertEqual(self.pg.get_attribute(f"{CARD} .status a", "href"), "https://t.me/casa_exemplo_bot")
                self.assertIn("Não conversa", self.row("Ana").inner_text())
                self.pg.click(f'{CARD} [data-a="telegram-link"][data-v="person.ana"]')
                self.pg.wait_for_selector("#f-telegram-code")
                code = self.pg.input_value("#f-telegram-code")
                self.assertRegex(code, r"^[A-Z2-9]{4}-[A-Z2-9]{4}$")
                self.assertEqual(self.pg.get_attribute(f"{CARD} a.btn.pri", "href"), "https://t.me/casa_exemplo_bot?start=" + code.replace("-", ""))
                self.assertTrue(self.pg.is_disabled(f'{CARD} [data-a="telegram-link"][data-v="person.ana"]'))
                self.shown("code", width)
                self.fake.deliver(message(ANA, text=code))
                self.pg.wait_for_function("() => document.querySelector('#telegram').innerText.includes('Ana Exemplo no Telegram')", timeout=12000)
                self.assertEqual(self.pg.locator("#f-telegram-code").count(), 0, "ligou: o código sai da tela sozinho")
                self.pg.click(f'{CARD} details.was-read summary')
                self.assertIn("Ligou o Telegram.", self.text(f"{CARD} .msgs"))
                self.shown("people", width)
                self.pg.click(f'{CARD} [data-a="telegram-unlink"]')
                self.notice("Ana não conversa mais pelo Telegram")
                self.assertEqual(self.account.read()["people"], {})
                self.pg.click(f'{CARD} [data-a="limpar"]')
                self.pg.wait_for_function("() => document.querySelector('#telegram details.was-read').innerText.includes('Nenhuma mensagem.')")
                self.pg.click(f'{CARD} [data-a="dados-pedir"]')
                self.assertIn("Quem conversa pelo Telegram é desligado.", self.text(f"{CARD} .data-confirm"))
                self.pg.click(f'{CARD} [data-a="dados-cancelar"]')
                self.pg.click(f'{CARD} [data-a="dados-pedir"]')
                self.pg.click(f'{CARD} [data-a="telegram-forget"]')
                self.notice("Token do Telegram apagado")
                self.assertFalse(os.path.exists(self.account.path))
                self.pg.click(f'{CARD} [data-a="telegram-toggle"]')
                self.notice("Telegram desligado")

    def ready(self):
        self.account.set_token(TOKEN)
        S.save_config({"telegram_on": True})
        self.integrations()
        self.pg.wait_for_selector(f"{CARD} .connection")

    def test_the_code_that_nobody_used(self):
        self.ready()
        self.put(telegram_account, "CODE_LASTS", 1)
        self.pg.click(f'{CARD} [data-a="telegram-link"][data-v="person.beto"]')
        self.pg.wait_for_function("() => document.querySelector('#telegram').innerText.includes('O código de Beto venceu.')")
        self.put(telegram_account, "CODE_LASTS", 600)
        self.pg.click(f'{CARD} .data-actions [data-a="telegram-link"]')
        self.pg.wait_for_selector("#f-telegram-code")
        self.pg.click(f'{CARD} [data-a="telegram-close"]')
        self.pg.wait_for_selector("#f-telegram-code", state="detached")
        self.account.forget()
        self.pg.click(f'{CARD} [data-a="telegram-link"][data-v="person.beto"]')
        self.notice("Salve antes o token do bot.")

    def test_what_stopped_shows_on_the_card(self):
        self.fake.fail["getUpdates"] = (409, {"ok": False, "description": "Conflict"})
        self.ready()
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector(f"{CARD} .status.error")
        self.assertEqual(self.text(f"{CARD} .status.error"), telegram.OTHER_PROGRAM)

    def test_who_left_the_house_is_disconnected_here(self):
        self.ready()
        self.account.link(self.account.new_code("person.carla_souza"), 5, "Carla")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("() => document.querySelector('#telegram').innerText.includes('Não está mais na casa.')")
        self.assertIn("Desligar", self.row("Carla Souza").inner_text())
        self.pg.click(f'{CARD} [data-a="telegram-unlink"]')
        self.notice("Carla Souza não conversa mais pelo Telegram")
        self.assertEqual(self.row("Carla Souza").count(), 0)


for _n in [n for n in dir(Services) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(Telegram, _n, None)
del Services
