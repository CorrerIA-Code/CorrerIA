"""O relógio do módulo: o que roda sozinho, e de quanto em quanto tempo. Uma tarefa nova entra aqui.

Muitas só olham a cada volta se chegou a hora delas: o prazo de verdade é o que a casa escolheu (o combustível, as lojas, os benefícios) ou o da própria tarefa
(a tabela da Anvisa, uma vez por semana; o aviso que não chegou, de 10 em 10 minutos)."""
import time
from typing import Callable, NamedTuple

from ai import usage
from data import config
from helpers import dates
from integrations import home_assistant, house_expenses, inventory, sensors
from search import on_its_own
from services import away, fuel, generics, list_sync, notices, restock, restock_rhythm
import settings
from shared.late_call import after
from stores import benefits, home_mark, routine, site_age

TURN = settings.SYNC_INTERVAL  # segundos


class Task(NamedTuple):
    name: str  # como o Registro diz quando ela falha
    run: Callable
    every: int = TURN


def _usage_of_the_day():
    """O dia virou: o sensor do Uso da IA começa de novo."""
    if usage._sensor_day["dia"] != dates.today_br() and home_assistant.ha_token():
        usage.publishes_usage_sensor()


def _waiting_purchase():
    """A compra que espera o InventarIA voltar."""
    if inventory._inv_queue() and restock.restock_enabled(config.load_config(), "inventario"):
        inventory.consumiveis_inventaria()


TASKS = (
    Task("sensor do uso da IA", _usage_of_the_day),
    Task("combustível na hora", after(fuel, "fuel_right_away")),
    Task("de que casa são os dados guardados", after(home_mark, "mark_what_is_kept")),
    Task("os Dias fora do CronologIA", after(away, "follow_cronologia")),
    Task("o que entra na lista na hora de repor", after(restock_rhythm, "due_on_the_spot")),
    Task("encontrar lojas", after(routine, "stores_on_the_spot")),
    Task("preços em dia", after(on_its_own, "prices_on_the_spot")),
    Task("benefícios das lojas", after(benefits, "ben_right_away")),
    Task("avisos que não chegaram", after(notices, "notify_pending")),
    Task("desde quando existe cada site", after(site_age, "sites_on_the_spot")),
    Task("tabela da Anvisa", after(generics, "cmed_right_away")),
    Task("sensores da lista", after(sensors, "sensors_iteration")),
    Task("o InventarIA", _waiting_purchase),
    Task("as compras no GerencIA", after(house_expenses, "settle_expenses")),
)
# à parte: uma tarefa lenta das outras não atrasa a lista do Home Assistant
LIST = (Task("lista do Home Assistant", after(list_sync, "sync_and_note")),)


def turn(tasks, number=0):
    """Uma volta. A tarefa que falha fica no Registro, e as outras seguem."""
    for task in tasks:
        if number % max(1, round(task.every / TURN)) == 0:
            try:
                task.run()
            except Exception as e:  # noqa: BLE001
                settings.log(f"{task.name}: {e}")


def loop(tasks):
    number = 0
    while True:
        turn(tasks, number)
        number += 1
        time.sleep(TURN)
