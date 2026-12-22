package com.arkadia.mie.core

/**
 * Minimal JSON codec for project metadata.
 *
 * `org.json` is an Android framework class whose methods throw on the JVM unit-test
 * classpath (see `tests/test_android_unit_test_classpath.py`), and persistence is
 * exactly the logic that must be tested off-device. Keeping the codec in pure Kotlin
 * keeps project state machine-testable without a device or a JSON runtime stub.
 */
internal class JsonException(message: String) : Exception(message)

internal object Json {

    fun encode(value: Any?): String = StringBuilder().also { write(it, value) }.toString()

    fun encodeObject(entries: Map<String, Any?>): String = encode(entries)

    private fun write(out: StringBuilder, value: Any?) {
        when (value) {
            null -> out.append("null")
            is String -> writeString(out, value)
            is Boolean -> out.append(if (value) "true" else "false")
            is Int, is Long -> out.append(value.toString())
            is Float -> writeDouble(out, value.toDouble())
            is Double -> writeDouble(out, value)
            is Map<*, *> -> {
                out.append('{')
                var first = true
                for ((k, v) in value) {
                    if (!first) out.append(',')
                    first = false
                    writeString(out, k as? String ?: k.toString())
                    out.append(':')
                    write(out, v)
                }
                out.append('}')
            }
            is Iterable<*> -> {
                out.append('[')
                var first = true
                for (v in value) {
                    if (!first) out.append(',')
                    first = false
                    write(out, v)
                }
                out.append(']')
            }
            is Array<*> -> write(out, value.toList())
            else -> writeString(out, value.toString())
        }
    }

    private fun writeDouble(out: StringBuilder, value: Double) {
        // Non-finite values are not representable in JSON; persisting them would make
        // the file unreadable, so they are written as null and rejected on read.
        out.append(if (value.isFinite()) value.toString() else "null")
    }

    private fun writeString(out: StringBuilder, value: String) {
        out.append('"')
        for (ch in value) {
            when (ch) {
                '"' -> out.append("\\\"")
                '\\' -> out.append("\\\\")
                '\n' -> out.append("\\n")
                '\r' -> out.append("\\r")
                '\t' -> out.append("\\t")
                else -> if (ch < ' ') out.append("\\u").append(ch.code.toString(16).padStart(4, '0')) else out.append(ch)
            }
        }
        out.append('"')
    }

    fun parse(text: String): Any? {
        val parser = Parser(text)
        val value = parser.readValue()
        parser.skipWhitespace()
        if (!parser.atEnd()) throw JsonException("Trailing content at ${parser.index}")
        return value
    }

    @Suppress("UNCHECKED_CAST")
    fun asObject(value: Any?): Map<String, Any?> =
        value as? Map<String, Any?> ?: throw JsonException("Expected object, found ${value?.javaClass?.simpleName}")

    /** Nullable object accessor, so callers do not need their own unchecked cast. */
    @Suppress("UNCHECKED_CAST")
    fun objectOrNull(value: Any?): Map<String, Any?>? = value as? Map<String, Any?>

    @Suppress("UNCHECKED_CAST")
    fun asArray(value: Any?): List<Any?> =
        value as? List<Any?> ?: throw JsonException("Expected array, found ${value?.javaClass?.simpleName}")

    fun string(map: Map<String, Any?>, key: String, default: String? = null): String {
        map[key]?.let { return it as? String ?: it.toString() }
        return default ?: throw JsonException("Missing string '$key'")
    }

    fun stringOrNull(map: Map<String, Any?>, key: String): String? = map[key] as? String

    fun double(map: Map<String, Any?>, key: String, default: Double): Double =
        (map[key] as? Number)?.toDouble() ?: default

    fun doubleOrNull(map: Map<String, Any?>, key: String): Double? = (map[key] as? Number)?.toDouble()

    fun int(map: Map<String, Any?>, key: String, default: Int): Int =
        (map[key] as? Number)?.toInt() ?: default

    fun long(map: Map<String, Any?>, key: String, default: Long): Long =
        (map[key] as? Number)?.toLong() ?: default

    fun boolean(map: Map<String, Any?>, key: String, default: Boolean): Boolean =
        map[key] as? Boolean ?: default

    private class Parser(private val text: String) {
        var index = 0

        fun atEnd(): Boolean = index >= text.length

        fun skipWhitespace() {
            while (index < text.length && text[index].isWhitespace()) index++
        }

        fun readValue(): Any? {
            skipWhitespace()
            if (atEnd()) throw JsonException("Unexpected end of input")
            return when (val ch = text[index]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> readString()
                't' -> readLiteral("true", true)
                'f' -> readLiteral("false", false)
                'n' -> readLiteral("null", null)
                else -> if (ch == '-' || ch.isDigit()) readNumber() else throw JsonException("Unexpected '$ch' at $index")
            }
        }

        private fun readLiteral(literal: String, value: Any?): Any? {
            if (!text.startsWith(literal, index)) throw JsonException("Expected '$literal' at $index")
            index += literal.length
            return value
        }

        private fun readObject(): Map<String, Any?> {
            index++ // '{'
            val map = LinkedHashMap<String, Any?>()
            skipWhitespace()
            if (peek() == '}') { index++; return map }
            while (true) {
                skipWhitespace()
                val key = readString()
                skipWhitespace()
                if (peek() != ':') throw JsonException("Expected ':' at $index")
                index++
                map[key] = readValue()
                skipWhitespace()
                when (peek()) {
                    ',' -> index++
                    '}' -> { index++; return map }
                    else -> throw JsonException("Expected ',' or '}' at $index")
                }
            }
        }

        private fun readArray(): List<Any?> {
            index++ // '['
            val list = ArrayList<Any?>()
            skipWhitespace()
            if (peek() == ']') { index++; return list }
            while (true) {
                list.add(readValue())
                skipWhitespace()
                when (peek()) {
                    ',' -> index++
                    ']' -> { index++; return list }
                    else -> throw JsonException("Expected ',' or ']' at $index")
                }
            }
        }

        private fun readString(): String {
            if (peek() != '"') throw JsonException("Expected string at $index")
            index++
            val sb = StringBuilder()
            while (true) {
                if (atEnd()) throw JsonException("Unterminated string")
                when (val ch = text[index++]) {
                    '"' -> return sb.toString()
                    '\\' -> {
                        if (atEnd()) throw JsonException("Unterminated escape")
                        when (val esc = text[index++]) {
                            '"' -> sb.append('"')
                            '\\' -> sb.append('\\')
                            '/' -> sb.append('/')
                            'b' -> sb.append('\b')
                            'f' -> sb.append('\u000C')
                            'n' -> sb.append('\n')
                            'r' -> sb.append('\r')
                            't' -> sb.append('\t')
                            'u' -> {
                                if (index + 4 > text.length) throw JsonException("Truncated unicode escape")
                                val hex = text.substring(index, index + 4)
                                sb.append(hex.toInt(16).toChar())
                                index += 4
                            }
                            else -> throw JsonException("Invalid escape '\\$esc'")
                        }
                    }
                    else -> sb.append(ch)
                }
            }
        }

        private fun readNumber(): Double {
            val start = index
            if (peek() == '-') index++
            while (!atEnd() && (text[index].isDigit() || text[index] in ".eE+-")) index++
            val slice = text.substring(start, index)
            return slice.toDoubleOrNull() ?: throw JsonException("Invalid number '$slice'")
        }

        private fun peek(): Char = if (atEnd()) '\u0000' else text[index]
    }
}
