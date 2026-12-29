package br.com.correria.relogio

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextClock
import android.widget.TextView
import br.com.correria.app.ScreenReader
import kotlin.math.roundToInt

private const val WRAP = LinearLayout.LayoutParams.WRAP_CONTENT
private const val FULL = LinearLayout.LayoutParams.MATCH_PARENT

/** As peças das telas do relógio: claro no fundo preto, letra de 14 para cima e nada de tocar com menos de 48 dp. */
class ViewKit(private val activity: Activity) {
    private val isRound = activity.resources.configuration.isScreenRound

    fun dp(n: Number) = (n.toFloat() * activity.resources.displayMetrics.density).roundToInt()
    private fun colorOf(id: Int) = activity.getColor(id)

    fun text(t: String, size: Float = 15f, colorId: Int = R.color.text_secondary, weight: Int = 400, centered: Boolean = true) = TextView(activity).apply {
        text = t
        textSize = size
        setTextColor(colorOf(colorId))
        typeface = Typeface.create(Typeface.SANS_SERIF, weight, false)
        if (centered) gravity = Gravity.CENTER_HORIZONTAL
    }

    fun title(t: String) = text(t, 18f, R.color.text, 700).apply { isAccessibilityHeading = true }

    fun groupTitle(t: String) = text(t, 14f, R.color.brand, 600).apply {
        isAccessibilityHeading = true
        layoutParams = LinearLayout.LayoutParams(FULL, WRAP).apply { topMargin = dp(10) }
    }

    fun clock() = TextClock(activity).apply {
        format24Hour = "HH:mm"
        format12Hour = "HH:mm"
        textSize = 14f
        setTextColor(colorOf(R.color.text_secondary))
        gravity = Gravity.CENTER_HORIZONTAL
    }

    private fun box(fillId: Int, radius: Int = 26) = GradientDrawable().apply {
        setColor(colorOf(fillId))
        cornerRadius = dp(radius).toFloat()
    }

    private fun icon(iconId: Int, colorId: Int, size: Int = 22) = ImageView(activity).apply {
        setImageResource(iconId)
        imageTintList = ColorStateList.valueOf(colorOf(colorId))
        layoutParams = LinearLayout.LayoutParams(dp(size), dp(size))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun button(t: String, iconId: Int, primary: Boolean = false, onTap: () -> Unit) = LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        minimumHeight = dp(52)
        setPadding(dp(14), dp(8), dp(14), dp(8))
        background = RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), box(if (primary) R.color.action else R.color.card), null)
        addView(icon(iconId, if (primary) R.color.text else R.color.brand, 20))
        addView(text(t, 16f, R.color.text, 600, centered = false).apply { setPadding(dp(8), 0, 0, 0) }, LinearLayout.LayoutParams(WRAP, WRAP))
        asButton(this, t)
        setOnClickListener { onTap() }
    }

    /** Um item do dia ou da lista. O toque em qualquer parte dele marca, e no que está feito volta atrás. doneLabel: «Feito» ou «Comprado». */
    fun row(item: Item, doneLabel: String, onTap: () -> Unit) = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = dp(52)
        setPadding(dp(14), dp(8), dp(14), dp(8))
        val base = box(R.color.card, 22)
        background = if (item.canTap) RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), base, null) else base
        if (item.canTap || item.isDone) addView(checkCircle(item.isDone))
        val canUndo = item.isDone && item.canTap
        val below = when {
            item.isWaiting -> "Vai quando a rede voltar"
            canUndo -> "Desfazer"
            item.isDone -> doneLabel
            else -> item.detail
        }
        addView(LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            if (item.canTap || item.isDone) setPadding(dp(10), 0, 0, 0)
            addView(text(item.name, 16f, if (item.isDone) R.color.text_secondary else R.color.text, 500, centered = false).apply { if (item.isDone) paintFlags = paintFlags or Paint.STRIKE_THRU_TEXT_FLAG })
            if (below.isNotEmpty()) addView(text(below, 14f, if (canUndo && !item.isWaiting) R.color.brand else if (item.isAlert) R.color.danger else R.color.text_secondary, centered = false))
        }, LinearLayout.LayoutParams(0, WRAP, 1f))
        isScreenReaderFocusable = true // o leitor de tela lê o item de uma vez
        contentDescription = listOf(item.name, item.detail, if (item.isDone) doneLabel else "", if (item.isWaiting) below else "").filter { it.isNotEmpty() }.joinToString(", ")
        if (item.canTap) {
            asButton(this, contentDescription.toString(), if (item.isDone) "Desfazer" else doneLabel)
            setOnClickListener { onTap() }
        }
    }

    private fun checkCircle(isDone: Boolean) = FrameLayout(activity).apply {
        layoutParams = LinearLayout.LayoutParams(dp(24), dp(24))
        background = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            if (isDone) setColor(colorOf(R.color.action)) else setStroke(dp(2), colorOf(R.color.text_secondary))
        }
        if (isDone) addView(icon(R.drawable.ic_check, R.color.text).apply { layoutParams = FrameLayout.LayoutParams(dp(16), dp(16), Gravity.CENTER) })
    }

    private fun asButton(view: View, label: String, actionLabel: String = "") {
        view.isClickable = true
        view.contentDescription = label
        view.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = Button::class.java.name
                if (actionLabel.isNotEmpty()) info.addAction(AccessibilityNodeInfo.AccessibilityAction(AccessibilityNodeInfo.ACTION_CLICK, actionLabel))
            }
        }
    }

    fun logo() = ImageView(activity).apply {
        setImageResource(R.drawable.logo)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        layoutParams = LinearLayout.LayoutParams(dp(40), dp(40)).apply { gravity = Gravity.CENTER_HORIZONTAL }
    }

    /** A tela inteira, que rola com o dedo e com a coroa. Na redonda, o começo e o fim ficam onde ela é larga. */
    fun page() = ScrollView(activity).apply {
        isFillViewport = true
        isFocusableInTouchMode = true // a coroa fala com quem tem o foco
        isVerticalScrollBarEnabled = true
        val screenHeight = resources.displayMetrics.heightPixels
        val screenWidth = resources.displayMetrics.widthPixels
        addView(LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            if (isRound) setPadding(screenWidth * 9 / 100, screenHeight * 9 / 100, screenWidth * 9 / 100, screenHeight * 28 / 100) else setPadding(dp(8), dp(8), dp(8), dp(24))
        })
    }

    fun fill(page: ScrollView, views: List<View>) = ScreenReader.keepPlace(page) {
        val column = page.getChildAt(0) as LinearLayout
        column.removeAllViews()
        for (view in views) {
            val params = (view.layoutParams as? LinearLayout.LayoutParams) ?: LinearLayout.LayoutParams(FULL, WRAP)
            if (column.childCount > 0 && params.topMargin == 0) params.topMargin = dp(6)
            column.addView(view, params)
        }
    }
}
