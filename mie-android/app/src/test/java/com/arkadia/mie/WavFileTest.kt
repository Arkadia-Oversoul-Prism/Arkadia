package com.arkadia.mie
import org.junit.Assert.*
import org.junit.Test
import java.io.File
class WavFileTest {
 @Test fun writesValidPcm16MonoHeaderAndPayloadLength() {
  val f=File.createTempFile("mie-test",".wav")
  try {
   val out=WavFile.begin(f,44100);out.write(byteArrayOf(1,2,3,4,5,6));WavFile.finish(out,44100)
   val b=f.readBytes()
   assertEquals("RIFF",String(b,0,4));assertEquals("WAVE",String(b,8,4))
   assertEquals("fmt ",String(b,12,4));assertEquals("data",String(b,36,4))
   assertEquals(42,le32(b,4));assertEquals(6,le32(b,40));assertEquals(44100,le32(b,24));assertEquals(16,le16(b,34))
  } finally { f.delete() }
 }
 private fun le16(b:ByteArray,i:Int)=(b[i].toInt() and 255) or ((b[i+1].toInt() and 255) shl 8)
 private fun le32(b:ByteArray,i:Int)=le16(b,i) or (le16(b,i+2) shl 16)
}