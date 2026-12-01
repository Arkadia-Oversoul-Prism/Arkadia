package com.arkadia.mie
import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.*
import java.io.File
import java.io.RandomAccessFile
import java.util.concurrent.atomic.AtomicBoolean

class MainActivity:Activity() {
    private lateinit var store:TrackStore
    private lateinit var list:LinearLayout
    private lateinit var status:TextView
    private lateinit var stopRec:Button
    private var selected:AudioTrack?=null
    private var player:MediaPlayer?=null
    private var recorder:AudioRecord?=null
    private var writer:RandomAccessFile?=null
    private var recFile:File?=null
    private var recThread:Thread?=null
    private val recording=AtomicBoolean(false)
    private val sampleRate=44100
    private val importCode=501
    private val micCode=502

    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        store=TrackStore(this); draw(); refresh()
    }
    private fun draw() {
        val scroll=ScrollView(this).apply { setBackgroundColor(0xff090D16.toInt()) }
        val page=LinearLayout(this).apply { orientation=1; setPadding(dp(20),dp(20),dp(20),dp(28)) }
        scroll.addView(page); setContentView(scroll)
        page.addView(label("MIE / STUDIO",12,0xff48D7C5.toInt(),true)); page.addView(space(12))
        page.addView(label("Make music.\nKeep the original.",30,Color.WHITE,true)); page.addView(space(8))
        page.addView(label("Your local-first recording and finishing workspace.",14,0xffAAB4C8.toInt())); page.addView(space(22))
        val project=panel()
        project.addView(label("CURRENT PROJECT",11,0xff48D7C5.toInt(),true))
        project.addView(label("My First Session",20,Color.WHITE,true))
        project.addView(label("Saved privately on this device",12,0xffAAB4C8.toInt()))
        page.addView(project); page.addView(space(16))
        val actions=LinearLayout(this).apply { orientation=0; gravity=Gravity.CENTER }
        actions.addView(button("＋ Import audio"){chooseAudio()},LinearLayout.LayoutParams(0,dp(54),1f))
        actions.addView(button("● Record"){requestMic()},LinearLayout.LayoutParams(0,dp(54),1f).apply { leftMargin=dp(10) })
        page.addView(actions); page.addView(space(8))
        stopRec=button("Stop recording"){stopRecording()}; stopRec.visibility=View.GONE
        page.addView(stopRec,LinearLayout.LayoutParams(-1,dp(48))); page.addView(space(22))
        page.addView(label("TRACKS",12,0xff48D7C5.toInt(),true)); page.addView(space(8))
        list=LinearLayout(this).apply { orientation=1 }; page.addView(list); page.addView(space(14))
        val transport=panel()
        transport.addView(label("PLAYBACK",11,0xff48D7C5.toInt(),true))
        transport.addView(button("▶ Play selected track"){playSelected()},LinearLayout.LayoutParams(-1,dp(48)))
        transport.addView(plainButton("Stop playback"){stopPlayback()})
        page.addView(transport); page.addView(space(14))
        val finish=panel()
        finish.addView(label("FINISHING DESK",11,0xff48D7C5.toInt(),true))
        finish.addView(label("Analysis · EQ · Compression · Mastering",15,Color.WHITE,true))
        finish.addView(label("Non-destructive processing and verified WAV export are next. Original sources stay untouched; final exports require your approval.",12,0xffAAB4C8.toInt()))
        page.addView(finish); page.addView(space(14))
        status=label("Ready · Offline",12,0xff48D7C5.toInt()); page.addView(status); page.addView(space(8))
        page.addView(label("MIE 0.1.0 • Audio stays on this device",11,0xff758198.toInt()))
    }
    private fun refresh() {
        list.removeAllViews()
        val tracks=store.tracks()
        if(tracks.isEmpty()) {
            list.addView(label("No tracks yet. Import a song or record a take to begin.",13,0xffAAB4C8.toInt()))
            return
        }
        tracks.forEachIndexed { i,t ->
            val row=LinearLayout(this).apply {
                orientation=0; gravity=Gravity.CENTER_VERTICAL
                setPadding(dp(12),dp(12),dp(12),dp(12))
                setBackgroundColor(if(selected?.id==t.id)0xff1B3440.toInt() else 0xff151D2B.toInt())
                setOnClickListener { selected=t; refresh(); status.text="Selected · "+t.title }
            }
            val info=LinearLayout(this).apply { orientation=1 }
            info.addView(label(t.title,14,Color.WHITE,true))
            info.addView(label(if(t.imported)"Imported source · preserved" else "Recorded WAV · source take",11,0xffAAB4C8.toInt()))
            row.addView(info,LinearLayout.LayoutParams(0,-2,1f))
            row.addView(label((i+1).toString(),12,0xff48D7C5.toInt(),true))
            list.addView(row,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin=dp(6) })
        }
        if(selected==null) selected=tracks.firstOrNull()
    }
    private fun chooseAudio() {
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply { addCategory(Intent.CATEGORY_OPENABLE); type="audio/*" },importCode)
    }
    @Deprecated("Legacy result API retained for Android 10 compatibility")
    override fun onActivityResult(req:Int,result:Int,data:Intent?) {
        super.onActivityResult(req,result,data)
        if(req==importCode && result==RESULT_OK) {
            val uri=data?.data ?: return
            try {
                val name=queryName(uri)
                val input=contentResolver.openInputStream(uri) ?: error("Cannot read audio")
                selected=store.importSource(name,input); refresh()
                status.text="Imported · original copied and preserved"
            } catch(e:Exception) { status.text="Import failed · "+e.message }
        }
    }
    private fun queryName(uri:Uri):String {
        var name=uri.lastPathSegment ?: "Imported audio"
        contentResolver.query(uri,null,null,null,null)?.use { c ->
            if(c.moveToFirst()) { val i=c.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME); if(i>=0) name=c.getString(i) ?: name }
        }
        return name
    }
    private fun requestMic() {
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),micCode)
        else startRecording()
    }
    override fun onRequestPermissionsResult(req:Int,p:Array<out String>,g:IntArray) {
        super.onRequestPermissionsResult(req,p,g)
        if(req==micCode && g.firstOrNull()==PackageManager.PERMISSION_GRANTED) startRecording()
        else if(req==micCode) status.text="Microphone permission not granted"
    }
    private fun startRecording() {
        if(recording.get()) return
        val min=AudioRecord.getMinBufferSize(sampleRate,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
        if(min<=0) { status.text="Recording unavailable on this device"; return }
        val audio=AudioRecord(MediaRecorder.AudioSource.MIC,sampleRate,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,maxOf(min,sampleRate))
        if(audio.state!=AudioRecord.STATE_INITIALIZED) { audio.release(); status.text="Could not initialize microphone"; return }
        val file=store.newRecordingFile(); val out=WavFile.begin(file,sampleRate)
        recorder=audio; recFile=file; writer=out; recording.set(true); stopRec.visibility=View.VISIBLE
        status.text="Recording · microphone input · source will be preserved"; audio.startRecording()
        recThread=Thread {
            val buffer=ByteArray(8192)
            try { while(recording.get()) { val n=audio.read(buffer,0,buffer.size); if(n>0) synchronized(out) { out.write(buffer,0,n) } } }
            catch(_:Exception) { }
        }.apply { name="MIE-AudioCapture"; start() }
    }
    private fun stopRecording() {
        if(!recording.getAndSet(false)) return
        try { recorder?.stop() } catch(_:Exception) { }
        recThread?.join()
        try { writer?.let { synchronized(it) { WavFile.finish(it,sampleRate) } } } catch(_:Exception) { }
        recorder?.release(); recorder=null; writer=null; recThread=null
        val f=recFile
        if(f!=null && f.exists() && f.length()>44) {
            selected=store.addRecording(f); refresh(); status.text="Take saved · original WAV preserved"
        } else status.text="Recording stopped · no audio captured"
        stopRec.visibility=View.GONE
    }
    private fun playSelected() {
        val t=selected ?: run { status.text="Select a track first"; return }
        stopPlayback()
        try {
            player=MediaPlayer().apply {
                setDataSource(t.file.absolutePath)
                setOnPreparedListener { it.start(); status.text="Playing · "+t.title }
                setOnCompletionListener { stopPlayback(); status.text="Playback complete · source unchanged" }
                setOnErrorListener { _,_,_ -> stopPlayback(); status.text="This audio format is not supported by this device"; true }
                prepareAsync()
            }
        } catch(e:Exception) { status.text="Playback failed · "+e.message }
    }
    private fun stopPlayback() { try { player?.stop() } catch(_:Exception) { }; player?.release(); player=null }
    override fun onDestroy() { if(recording.get()) stopRecording(); stopPlayback(); super.onDestroy() }
    private fun panel()=LinearLayout(this).apply { orientation=1; setPadding(dp(16),dp(14),dp(16),dp(14)); setBackgroundColor(0xff151D2B.toInt()) }
    private fun label(s:String,size:Int,color:Int,bold:Boolean=false)=TextView(this).apply { text=s; textSize=size.toFloat(); setTextColor(color); if(bold)setTypeface(typeface,Typeface.BOLD); setLineSpacing(dp(2).toFloat(),1f) }
    private fun button(s:String,action:()->Unit)=Button(this).apply { text=s; isAllCaps=false; textSize=14f; setTextColor(0xff07131B.toInt()); setBackgroundColor(0xff48D7C5.toInt()); setOnClickListener { action() } }
    private fun plainButton(s:String,action:()->Unit)=Button(this).apply { text=s; isAllCaps=false; setTextColor(Color.WHITE); setBackgroundColor(0xff293548.toInt()); setOnClickListener { action() } }
    private fun space(h:Int)=View(this).apply { layoutParams=LinearLayout.LayoutParams(1,dp(h)) }
    private fun dp(v:Int)=(v*resources.displayMetrics.density).toInt()
}