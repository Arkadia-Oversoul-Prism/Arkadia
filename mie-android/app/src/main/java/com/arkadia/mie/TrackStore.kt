package com.arkadia.mie
import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.util.UUID
internal data class AudioTrack(val id:String,val title:String,val file:File,val imported:Boolean)
/** App-private append-only source storage. No edit operation writes into a source file. */
internal class TrackStore(context:Context) {
    private val root=File(context.filesDir,"mie-projects/default-session").apply{mkdirs()}
    private val audio=File(root,"sources").apply{mkdirs()}
    private val index=File(root,"tracks.json")
    fun tracks():List<AudioTrack> = try {
        if(!index.exists()) emptyList() else {
            val a=JSONArray(index.readText())
            (0 until a.length()).mapNotNull { i ->
                val o=a.getJSONObject(i); val f=File(audio,o.getString("file"))
                if(f.isFile) AudioTrack(o.getString("id"),o.getString("title"),f,o.optBoolean("imported")) else null
            }
        }
    } catch(_:Exception){ emptyList() }
    fun importSource(name:String,input:InputStream):AudioTrack {
        val id=UUID.randomUUID().toString()
        val title=name.substringAfterLast('/').ifBlank{"Imported audio"}
        val ext=title.substringAfterLast('.',"audio").take(8).lowercase()
        val f=File(audio,"$id.$ext")
        input.use { src -> f.outputStream().use { src.copyTo(it) } }
        return add(AudioTrack(id,title,f,true))
    }
    fun newRecordingFile()=File(audio,"${UUID.randomUUID()}.wav")
    fun addRecording(file:File)=add(AudioTrack(file.nameWithoutExtension,"Take ${tracks().size+1}",file,false))
    private fun add(t:AudioTrack):AudioTrack {
        val a=JSONArray()
        (tracks()+t).forEach { a.put(JSONObject().put("id",it.id).put("title",it.title).put("file",it.file.name).put("imported",it.imported)) }
        val tmp=File(root,"tracks.json.tmp"); tmp.writeText(a.toString(2))
        check(tmp.renameTo(index) || run { index.delete(); tmp.renameTo(index) })
        return t
    }
}