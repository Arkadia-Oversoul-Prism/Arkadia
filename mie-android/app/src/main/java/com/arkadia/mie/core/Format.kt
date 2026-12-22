package com.arkadia.mie.core

/** Display formatting shared by the screens, kept pure so it is covered by unit tests. */
internal object Format {

    fun duration(ms: Double): String {
        if (ms <= 0.0) return "0:00"
        val totalSeconds = (ms / 1000.0).toInt()
        return "%d:%02d".format(totalSeconds / 60, totalSeconds % 60)
    }

    fun dB(value: Double): String =
        if (value <= Db.FLOOR) "-inf dB" else "${decimals(value, 1)} dB"

    fun percent(value: Double): String = "${decimals(value, 2)} %"

    /** Milli-full-scale, the unit the engine reports DC offset in. */
    fun milli(value: Double): String = "${decimals(value * 1000, 2)} mFS"

    fun hz(value: Double): String =
        if (value >= 1000.0) "${decimals(value / 1000.0, 1)} kHz" else "${decimals(value, 0)} Hz"

    fun decimals(value: Double, places: Int): String =
        if (!value.isFinite()) "n/a" else String.format(java.util.Locale.US, "%.${places}f", value)

    fun bytes(count: Long): String = when {
        count >= 1 shl 20 -> "${decimals(count / (1 shl 20).toDouble(), 1)} MB"
        count >= 1 shl 10 -> "${count / (1 shl 10)} KB"
        else -> "$count B"
    }
}
