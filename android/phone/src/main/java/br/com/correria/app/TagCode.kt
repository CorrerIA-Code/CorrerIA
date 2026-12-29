package br.com.correria.app

import java.io.IOException
import java.security.SecureRandom
import java.util.Base64

/** O que vai numa etiqueta de encostar: um código sorteado, num tipo só do CorrerIA. Sem nome, endereço nem chave, quem acha a etiqueta não aprende nada. */
object TagCode {
    const val MIME = "application/vnd.correria.etiqueta" // também no filtro do AndroidManifest.xml
    private const val LENGTH = 22 // 16 bytes em base64
    private val SHAPE = Regex("[A-Za-z0-9_-]{$LENGTH}")
    private val random = SecureRandom()

    /** O que a gravação ocupa: o cabeçalho, o tipo e o código. */
    val size = 3 + MIME.length + LENGTH

    fun create(): String = Base64.getUrlEncoder().withoutPadding().encodeToString(ByteArray(16).also { random.nextBytes(it) })

    /** O código de uma etiqueta nossa; null na de outro tipo ou de tamanho estranho. */
    fun from(type: String, payload: ByteArray): String? =
        if (type != MIME || payload.size != LENGTH) null else payload.decodeToString().takeIf { SHAPE.matches(it) }
}

/** O que está gravado numa etiqueta. */
class TagContent(val type: String, val payload: ByteArray)

/** Uma etiqueta perto do celular: a de verdade (NfcChip, no TagReader.kt) ou a de mentira dos testes. */
interface TagChip {
    val id: String
    val content: TagContent? // null: em branco
    val writable: Boolean
    val capacity: Int

    @Throws(IOException::class)
    fun write(code: String)
}

sealed interface TagAnswer {
    data class Ready(val code: String) : TagAnswer

    /** Já tem outra coisa gravada: a pessoa decide. */
    data class Taken(val chip: String) : TagAnswer
    data class Failed(val why: String) : TagAnswer
}

object TagLinker {
    const val NOT_WRITABLE = "Esta etiqueta não aceita gravação. Use uma etiqueta NFC nova, como a NTAG213."
    const val MOVED = "A etiqueta saiu antes da hora. Toque em Ler agora e deixe o celular parado nela."

    /** known: os códigos que a tela já usa. replace: a etiqueta em que a pessoa aceitou gravar por cima. */
    fun link(chip: TagChip, known: Set<String> = emptySet(), replace: String = ""): TagAnswer {
        val code = chip.content?.let { TagCode.from(it.type, it.payload) }
        // a nossa que esta tela não conhece pode ser de outro módulo: com um código novo, ela fica só de quem a leu por último
        if (code != null && (code in known || !chip.writable)) return TagAnswer.Ready(code)
        if (!chip.writable || chip.capacity < TagCode.size) return TagAnswer.Failed(NOT_WRITABLE)
        if (chip.content != null && code == null && (replace.isEmpty() || chip.id != replace)) return TagAnswer.Taken(chip.id)
        val fresh = TagCode.create()
        return try {
            chip.write(fresh)
            TagAnswer.Ready(fresh)
        } catch (_: IOException) { // quem escreve já pôs no registro
            TagAnswer.Failed(MOVED)
        }
    }
}
