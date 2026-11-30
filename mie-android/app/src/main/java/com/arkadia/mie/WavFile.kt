package com.arkadia.mie
import java.io.File
import java.io.RandomAccessFile
internal object WavFile {
    fun begin(file: File, rate: Int = 44100): RandomAccessFile {
        file.parentFile?.mkdirs()
        return RandomAccessFile(file, "rw").apply { setLength(0); header(this, rate, 0) }
    }
    fun finish(out: RandomAccessFile, rate: Int = 44100) {
        val bytes = (out.length() - 44).toInt().coerceAtLeast(0)
        out.seek(0); header(out, rate, bytes); out.fd.sync(); out.close()
    }
    private fun header(o: RandomAccessFile, r: Int, n: Int) {
        fun s(v: String) = o.write(v.toByteArray(Charsets.US_ASCII))
        fun u16(v: Int) { o.write(v and 255); o.write((v shr 8) and 255) }
        fun u32(v: Int) { u16(v and 65535); u16((v ushr 16) and 65535) }
        s("RIFF"); u32(36+n); s("WAVE"); s("fmt "); u32(16); u16(1); u16(1)
        u32(r); u32(r*2); u16(2); u16(16); s("data"); u32(n)
    }
}