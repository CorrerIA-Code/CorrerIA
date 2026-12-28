package br.com.correria.relogio

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId

class TelaTest {
    private val dia = "2026-11-02"
    private fun hoje() = JSONObject("""{"titulo":"Hoje, segunda 02/11","dia":"$dia","chegou":5,"avisos":["O ResolvIA não respondeu."],"vazio":"","grupos":[{"titulo":"Remédios","itens":[
        {"id":"","nome":"Dentista","detalhe":"15:00","feito":false,"tom":"","pode":false,"volta":false},
        {"id":"c|1","nome":"Colírio","detalhe":"20:00","feito":false,"tom":"atrasado","pode":true,"volta":true},
        {"id":"c|2","nome":"Café","detalhe":"","feito":true,"tom":"","pode":false,"volta":false},
        {"id":"c|3","nome":"Sem volta","detalhe":"","feito":false,"tom":"","pode":true,"volta":false}]}]}""")

    private fun itens(fila: JSONArray = JSONArray(), rota: String = HOJE) = Tela.ler(hoje(), fila, rota).grupos[0].itens
    private fun JSONArray.por(id: String, feito: Boolean, rota: String = HOJE, dia: String = this@TelaTest.dia) = Fila.por(this, rota, id, feito, dia)

    @Test
    fun `a tela como veio`() {
        val t = Tela.ler(hoje(), JSONArray(), HOJE)
        assertEquals(listOf("Hoje, segunda 02/11", dia, 5L, listOf("O ResolvIA não respondeu."), ""), listOf(t.titulo, t.dia, t.chegou, t.avisos, t.vazio))
        assertEquals(listOf("Dentista false false", "Colírio false true", "Café true false", "Sem volta false true"), t.grupos[0].itens.map { "${it.nome} ${it.feito} ${it.pode}" })
        assertEquals(listOf(false, true, false, false), t.grupos[0].itens.map { it.alerta })
        assertTrue(Tela.ler(JSONObject(), JSONArray(), HOJE).grupos.isEmpty())
    }

    @Test
    fun `o toque que espera a rede aparece por cima, só no dia e na lista dele`() {
        val i = itens(JSONArray().por("c|1", true))[1]
        assertTrue(i.feito && i.pode && !i.espera)
        assertTrue("só diz que espera quando não foi", Tela.ler(hoje(), JSONArray().por("c|1", true), HOJE, parada = true).grupos[0].itens[1].espera)
        assertFalse(itens(JSONArray().por("c|1", true, COMPRAS))[1].feito)
        assertFalse(itens(JSONArray().por("c|1", true, dia = "2026-11-01"))[1].feito)
        assertFalse("o app não deixa voltar atrás", itens(JSONArray().por("c|3", true))[3].pode)
    }

    @Test
    fun `um item tem um toque só, o último`() {
        val f = JSONArray().por("c|1", true).por("c|2", true).por("c|1", false)
        assertEquals(listOf("c|2 true", "c|1 false"), Tela.lista(f).map { "${it.optString("id")} ${it.optBoolean("feito")}" })
        assertEquals(3, f.por("c|1", true, COMPRAS).length())
    }

    @Test
    fun `o que o site respondeu sai da fila, e o toque de depois fica`() {
        val foi = JSONArray().por("c|1", true)
        assertEquals(0, Fila.tirar(foi, foi.getJSONObject(0)).length())
        val outro = foi.por("c|1", false)
        assertEquals(1, Fila.tirar(outro, foi.getJSONObject(0)).length())
        assertEquals("a fila guardada e lida de novo é a mesma", 0, Fila.tirar(JSONArray(foi.toString()), foi.getJSONObject(0)).length())
    }

    @Test
    fun `o que chegou ao site muda a tela guardada`() {
        val antes = hoje()
        val t = Tela.marcar(antes, "c|1", true)
        val i = Tela.ler(t, JSONArray(), HOJE).grupos[0].itens[1]
        assertTrue(i.feito && i.pode && !i.espera && !i.alerta)
        assertEquals("a de antes não muda", hoje().toString(), antes.toString())
        assertFalse(Tela.ler(Tela.marcar(antes, "c|3", true), JSONArray(), HOJE).grupos[0].itens[3].pode)
        assertTrue(Tela.ler(Tela.marcar(t, "c|1", false), JSONArray(), HOJE).grupos[0].itens[1].pode)
        assertEquals("o que já está assim fica", hoje().toString(), Tela.marcar(antes, "c|2", true).toString())
    }

    @Test
    fun `de quando é o que está na tela`() {
        val fuso = ZoneId.of("America/Sao_Paulo")
        val ms = LocalDateTime.of(2026, 11, 2, 14, 5).atZone(fuso).toInstant().toEpochMilli()
        assertEquals("das 14:05", Lista.quando(ms, LocalDate.of(2026, 11, 2), fuso))
        assertEquals("de 02/11 às 14:05", Lista.quando(ms, LocalDate.of(2026, 11, 3), fuso))
    }
}
