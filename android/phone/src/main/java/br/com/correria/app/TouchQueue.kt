package br.com.correria.app

import java.io.IOException
import java.util.UUID

/** Um toque numa etiqueta: o número dele, o código dela, a hora e o login de quem encostou. */
data class Touch(val id: String, val code: String, val at: Long, val person: String) {
    fun line() = "$id $code $at $person"

    companion object {
        fun parse(line: String): Touch? {
            val parts = line.split(' ', limit = 4)
            val at = parts.getOrNull(2)?.toLongOrNull()
            return if (parts.size < 4 || at == null) null else Touch(parts[0], parts[1], at, parts[3])
        }
    }
}

/** O que o site respondeu a um toque. */
sealed interface TouchReply {
    data class Say(val text: String) : TouchReply
    data class Open(val place: String) : TouchReply

    /** Nada a dizer: o site já tinha recebido este toque, ou ele era de outra pessoa. */
    data object Done : TouchReply
    data object Later : TouchReply
    data object SignIn : TouchReply

    companion object {
        const val NO_OWNER = "Esta etiqueta não está ligada a nada. Abra a rotina, o remédio ou o cômodo e toque em Ler agora."
        const val REFUSED = "O site não aceitou o toque. Atualize o site do CorrerIA e encoste de novo."

        fun from(status: Int, title: String, phrase: String, place: String, nobody: Boolean): TouchReply = when {
            status == 401 -> SignIn
            status == 409 -> Done
            status == 429 || status >= 500 -> Later
            status != 200 -> Say(REFUSED)
            place.startsWith("/correria") -> Open(place)
            nobody -> Say(NO_OWNER)
            title.isNotEmpty() -> Say("$title · $phrase")
            else -> Done
        }
    }
}

/**
 * Os toques que o site ainda não recebeu. Cada um é guardado antes de ir e só sai com a resposta: sem internet, espera; com a resposta perdida no
 * caminho, vai de novo com o mesmo número, e o site não o conta duas vezes.
 */
class TouchQueue(private val load: () -> String, private val save: (String) -> Unit, private val send: (Touch, Long) -> TouchReply, private val clock: () -> Long) {
    private val waiting get() = load().lines().mapNotNull { Touch.parse(it) }

    private fun store(list: List<Touch>) = save(list.joinToString("\n") { it.line() })

    fun isEmpty(): Boolean = waiting.isEmpty()

    @Synchronized
    fun add(code: String, person: String): Touch {
        val touch = Touch(UUID.randomUUID().toString(), code, clock(), person)
        store((waiting + touch).takeLast(MAX))
        return touch
    }

    @Synchronized
    fun remove(id: String) = store(waiting.filter { it.id != id })

    /** Manda do mais velho ao mais novo e para no primeiro que não foi. Devolve a resposta do toque de agora (current). */
    fun flush(person: String, current: String = ""): TouchReply {
        var reply: TouchReply = TouchReply.Done
        while (true) {
            val touch = waiting.firstOrNull() ?: return reply
            val age = maxOf(0L, clock() - touch.at)
            val answer = when {
                age > MAX_AGE || touch.person != person -> TouchReply.Done
                else -> try {
                    send(touch, age)
                } catch (_: IOException) { // sem internet, ou o site fora do ar: o toque espera
                    TouchReply.Later
                }
            }
            if (answer == TouchReply.Later || answer == TouchReply.SignIn) return answer
            remove(touch.id)
            if (touch.id == current) reply = answer
        }
    }

    companion object {
        const val MAX = 5_000 // só um defeito chega lá
        const val MAX_AGE = 90 * 24 * 60 * 60_000L // depois disso o site também não aceita
    }
}
