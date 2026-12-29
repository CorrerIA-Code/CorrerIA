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
class NoticeKeys(val publicKey: ByteArray, val privateKey: ByteArray, val secret: ByteArray)

/** Os avisos chegam cifrados só para este celular (RFC 8291, o par do cifrar() do site/app/lib/notices.js): o Google entrega sem ler. */
object NoticeCipher {
    private val curve: ECParameterSpec by lazy {
        AlgorithmParameters.getInstance("EC").apply { init(ECGenParameterSpec("secp256r1")) }.getParameterSpec(ECParameterSpec::class.java)
    }

    fun toBase64(b: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(b)
    fun fromBase64(t: String): ByteArray = Base64.getUrlDecoder().decode(t)

    fun newKeys(): NoticeKeys {
        val pair = KeyPairGenerator.getInstance("EC").apply { initialize(ECGenParameterSpec("secp256r1")) }.generateKeyPair()
        val w = (pair.public as ECPublicKey).w
        return NoticeKeys(byteArrayOf(4) + to32Bytes(w.affineX) + to32Bytes(w.affineY), to32Bytes((pair.private as ECPrivateKey).s), ByteArray(16).also { SecureRandom().nextBytes(it) })
    }

    /** O aviso aberto. O que não é para este celular, ou veio mexido, levanta um erro. */
    fun decrypt(body: ByteArray, keys: NoticeKeys): ByteArray {
        val b = ByteBuffer.wrap(body)
        val salt = ByteArray(16).also { b.get(it) }
        b.getInt() // o tamanho de cada parte: um aviso cabe numa só
        val senderKey = ByteArray(b.get().toInt() and 0xff).also { b.get(it) }
        require(senderKey.size == 65 && senderKey[0] == 4.toByte()) { "a chave do aviso não vale" }
        val factory = KeyFactory.getInstance("EC")
        val point = ECPoint(BigInteger(1, senderKey.copyOfRange(1, 33)), BigInteger(1, senderKey.copyOfRange(33, 65)))
        val shared = KeyAgreement.getInstance("ECDH").run {
            init(factory.generatePrivate(ECPrivateKeySpec(BigInteger(1, keys.privateKey), curve)))
            doPhase(factory.generatePublic(ECPublicKeySpec(point, curve)), true)
            generateSecret()
        }
        val base = hkdf(shared, keys.secret, "WebPush: info\u0000".toByteArray() + keys.publicKey + senderKey, 32)
        val plain = Cipher.getInstance("AES/GCM/NoPadding").run {
            init(Cipher.DECRYPT_MODE, SecretKeySpec(hkdf(base, salt, "Content-Encoding: aes128gcm\u0000".toByteArray(), 16), "AES"), GCMParameterSpec(128, hkdf(base, salt, "Content-Encoding: nonce\u0000".toByteArray(), 12)))
            doFinal(body, b.position(), b.remaining())
        }
        val end = plain.indexOfLast { it != 0.toByte() } // depois do texto vêm um 2 e os zeros que escondem o tamanho
        require(end >= 0 && plain[end] == 2.toByte()) { "o aviso veio cortado" }
        return plain.copyOf(end)
    }

    private fun hkdf(key: ByteArray, salt: ByteArray, info: ByteArray, length: Int): ByteArray {
        val extracted = hmac(salt, key)
        return hmac(extracted, info + 1.toByte()).copyOf(length)
    }

    private fun hmac(key: ByteArray, data: ByteArray): ByteArray = Mac.getInstance("HmacSHA256").run {
        init(SecretKeySpec(key, "HmacSHA256"))
        doFinal(data)
    }

    private fun to32Bytes(n: BigInteger): ByteArray = n.toByteArray().let { b -> ByteArray(32).also { b.copyInto(it, maxOf(0, 32 - b.size), maxOf(0, b.size - 32)) } }
}
