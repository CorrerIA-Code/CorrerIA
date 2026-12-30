package br.com.correria.app

import android.app.Activity
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.net.Uri
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import kotlin.math.roundToInt

/** A tela do Android em que a pessoa muda as permissões deste aplicativo. */
fun Activity.openAppInfo() = startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))

/** As peças das telas do próprio aplicativo, com as cores e as medidas do site (site/app/www/site.css). */
class ViewKit(private val activity: Activity) {
    fun dp(n: Number) = (n.toFloat() * activity.resources.displayMetrics.density).roundToInt()
    fun colorOf(id: Int) = activity.getColor(id)

    fun text(t: String, size: Float = 15f, colorId: Int = R.color.text_secondary, weight: Int = 400) = TextView(activity).apply {
        text = t
        textSize = size
        setTextColor(colorOf(colorId))
        setLineSpacing(0f, 1.15f)
        typeface = Typeface.create(Typeface.SANS_SERIF, weight, false)
    }

    fun title(t: String, size: Float = 34f) = text(t, size, R.color.text).apply {
        typeface = Typeface.create("sans-serif-condensed", Typeface.BOLD)
        setLineSpacing(0f, 1.05f)
        isAccessibilityHeading = true
    }

    fun box(fill: Int, stroke: Int = 0, radius: Int = 12) = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = dp(radius).toFloat()
        if (stroke != 0) setStroke(dp(1.5), stroke)
    }

    fun icon(iconId: Int, colorId: Int, size: Int = 20) = ImageView(activity).apply {
        setImageResource(iconId)
        imageTintList = ColorStateList.valueOf(colorOf(colorId))
        layoutParams = LinearLayout.LayoutParams(dp(size), dp(size))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    /** O ícone de um título: no quadrado claro da cor do app. */
    fun iconBadge(iconId: Int, size: Int = 38, radius: Int = 10) = LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        background = box(colorOf(R.color.brand) and 0x00FFFFFF or 0x33000000, radius = radius)
        layoutParams = LinearLayout.LayoutParams(dp(size), dp(size))
        addView(icon(iconId, R.color.brand_text))
    }

    /** 50 por 30, na cor do app quando ligada, como a do site. */
    fun toggle(label: String, isOn: Boolean) = Switch(activity).apply {
        fun track(colorId: Int) = GradientDrawable().apply {
            setColor(colorOf(colorId))
            cornerRadius = dp(15).toFloat()
            setSize(dp(50), dp(30))
            setPadding(dp(3), dp(4), dp(3), dp(4)) // com menos em cima e embaixo que a bola, o Android encolhe o trilho
        }
        val thumb = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(colorOf(android.R.color.white))
            setSize(dp(22), dp(22))
        }
        thumbTintList = null
        trackTintList = null
        thumbDrawable = InsetDrawable(thumb, 0, dp(4), 0, dp(4))
        trackDrawable = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_checked), track(R.color.brand))
            addState(intArrayOf(), track(R.color.border))
        }
        switchMinWidth = dp(50)
        background = null
        minHeight = dp(48)
        contentDescription = label
        isChecked = isOn
    }

    fun button(t: String, iconId: Int, primary: Boolean = false, onTap: () -> Unit) = LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        minimumHeight = dp(50)
        setPadding(dp(18), dp(10), dp(18), dp(10))
        val base = if (primary) box(colorOf(R.color.action)) else box(colorOf(R.color.card), colorOf(R.color.border))
        background = RippleDrawable(ColorStateList.valueOf(0x22808080), base, null)
        val labelColor = if (primary) android.R.color.white else R.color.text
        addView(icon(iconId, labelColor, 18))
        addView(text(t, 15f, labelColor, if (primary) 600 else 500).apply {
            setPadding(dp(8), 0, 0, 0)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        })
        asButton(this, t)
        setOnClickListener { onTap() }
    }

    fun asButton(view: View, label: String) {
        view.isFocusable = true
        view.contentDescription = label
        view.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: android.view.accessibility.AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = android.widget.Button::class.java.name
            }
        }
    }

    /** O Voltar redondo do alto: o círculo tem 44 dp e o toque, 48. */
    fun backButton(onTap: () -> Unit) = LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        val circle = InsetDrawable(box(colorOf(R.color.brand) and 0x00FFFFFF or 0x33000000, radius = 22), dp(2))
        background = RippleDrawable(ColorStateList.valueOf(0x22808080), circle, null)
        layoutParams = LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(-dp(2), 0, -dp(2), 0) }
        addView(icon(R.drawable.ic_back, R.color.brand_text))
        asButton(this, "Voltar")
        setOnClickListener { onTap() }
    }

    fun column(vararg views: View, gap: Int = 0) = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        for (view in views) append(this, view, gap)
    }

    fun append(column: LinearLayout, view: View, gap: Int = 0) {
        val params = (view.layoutParams as? LinearLayout.LayoutParams) ?: LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        if (column.childCount > 0 && params.topMargin == 0) params.topMargin = dp(gap)
        column.addView(view, params)
    }

    fun card(vararg views: View, gap: Int = 14) = column(*views, gap = gap).apply {
        setPadding(dp(18), dp(20), dp(18), dp(20))
        background = box(colorOf(R.color.card), colorOf(R.color.divider), 20)
    }

    /** Uma tela inteira que rola, com a largura do site e fora das barras do Android. */
    fun page(content: LinearLayout, centered: Boolean = false) = ScrollView(activity).apply {
        isFillViewport = true
        setBackgroundColor(colorOf(R.color.background))
        clipToPadding = false
        content.setPadding(dp(16), dp(22), dp(16), dp(40))
        if (centered) content.gravity = Gravity.CENTER_VERTICAL
        val contentWidth = minOf(resources.displayMetrics.widthPixels, dp(640))
        addView(content, android.widget.FrameLayout.LayoutParams(contentWidth, android.widget.FrameLayout.LayoutParams.MATCH_PARENT, Gravity.CENTER_HORIZONTAL))
    }

    /** O conteúdo fica fora das barras do Android, do recorte da câmera e do teclado. */
    fun keepOffBars(root: View) {
        root.setBackgroundColor(colorOf(R.color.background))
        root.setOnApplyWindowInsetsListener { view, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsets.CONSUMED
        }
        val isLight = activity.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK != Configuration.UI_MODE_NIGHT_YES
        val lightBars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
        activity.window.insetsController?.setSystemBarsAppearance(if (isLight) lightBars else 0, lightBars)
    }
}
