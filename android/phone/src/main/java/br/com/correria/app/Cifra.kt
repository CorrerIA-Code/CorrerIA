package br.com.correria.app

import java.math.BigInteger
import java.nio.ByteBuffer
import java.security.AlgorithmParameters
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.SecureRandom
import java.security.interfaces.ECPrivateKey
import java.security.interfaces.ECPublicKey
import java.security.spec.ECGenParameterSpec
import java.security.spec.ECParameterSpec
import java.security.spec.ECPoint
import java.security.spec.ECPrivateKeySpec
import java.security.spec.ECPublicKeySpec
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyAgreement
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** O que abre os avisos deste celular: a chave pública e o segredo vão ao site, a privada não sai daqui. */
class Chaves(val publica: ByteArray, val privada: ByteArray, val segredo: ByteArray)

/** Os avisos chegam cifrados só para este celular (RFC 8291, o par do cifrar() do site/app/lib/notices.js): o Google entrega sem ler. */
object Cifra {
    private val curva: ECParameterSpec by lazy {
        AlgorithmParameters.getInstance("EC").apply { init(ECGenParameterSpec("secp256r1")) }.getParameterSpec(ECParameterSpec::class.java)
    }

    fun b64(b: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(b)
    fun deB64(t: String): ByteArray = Base64.getUrlDecoder().decode(t)

    fun novas(): Chaves {
        val par = KeyPairGenerator.getInstance("EC").apply { initialize(ECGenParameterSpec("secp256r1")) }.generateKeyPair()
        val w = (par.public as ECPublicKey).w
        return Chaves(byteArrayOf(4) + em32(w.affineX) + em32(w.affineY), em32((par.private as ECPrivateKey).s), ByteArray(16).also { SecureRandom().nextBytes(it) })
    }

    /** O aviso aberto. O que não é para este celular, ou veio mexido, levanta um erro. */
    fun abrir(corpo: ByteArray, c: Chaves): ByteArray {
        val b = ByteBuffer.wrap(corpo)
        val sal = ByteArray(16).also { b.get(it) }
        b.getInt() // o tamanho de cada parte: um aviso cabe numa só
        val dele = ByteArray(b.get().toInt() and 0xff).also { b.get(it) }
        require(dele.size == 65 && dele[0] == 4.toByte()) { "a chave do aviso não vale" }
        val fabrica = KeyFactory.getInstance("EC")
        val ponto = ECPoint(BigInteger(1, dele.copyOfRange(1, 33)), BigInteger(1, dele.copyOfRange(33, 65)))
        val junto = KeyAgreement.getInstance("ECDH").run {
            init(fabrica.generatePrivate(ECPrivateKeySpec(BigInteger(1, c.privada), curva)))
            doPhase(fabrica.generatePublic(ECPublicKeySpec(ponto, curva)), true)
            generateSecret()
        }
        val base = hkdf(junto, c.segredo, "WebPush: info\u0000".toByteArray() + c.publica + dele, 32)
        val claro = Cipher.getInstance("AES/GCM/NoPadding").run {
            init(Cipher.DECRYPT_MODE, SecretKeySpec(hkdf(base, sal, "Content-Encoding: aes128gcm\u0000".toByteArray(), 16), "AES"), GCMParameterSpec(128, hkdf(base, sal, "Content-Encoding: nonce\u0000".toByteArray(), 12)))
            doFinal(corpo, b.position(), b.remaining())
        }
        val fim = claro.indexOfLast { it != 0.toByte() } // depois do texto vêm um 2 e os zeros que escondem o tamanho
        require(fim >= 0 && claro[fim] == 2.toByte()) { "o aviso veio cortado" }
        return claro.copyOf(fim)
    }

    private fun hkdf(chave: ByteArray, sal: ByteArray, para: ByteArray, tamanho: Int): ByteArray {
        val meio = hmac(sal, chave)
        return hmac(meio, para + 1.toByte()).copyOf(tamanho)
    }

    private fun hmac(chave: ByteArray, d: ByteArray): ByteArray = Mac.getInstance("HmacSHA256").run {
        init(SecretKeySpec(chave, "HmacSHA256"))
        doFinal(d)
    }

    private fun em32(n: BigInteger): ByteArray = n.toByteArray().let { b -> ByteArray(32).also { b.copyInto(it, maxOf(0, 32 - b.size), maxOf(0, b.size - 32)) } }
}
