package com.arkadia.mie

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.MediaStore
import com.arkadia.mie.core.ExportDestination
import com.arkadia.mie.core.ExportVerification
import com.arkadia.mie.core.ExportVerifier
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/**
 * Publishes a finished master where the artist can actually find it.
 *
 * Two destinations are supported, both without asking for broad storage access (the app targets
 * API 34 and declares no storage permission):
 *
 * - **MediaStore** for `Music/MIE Studio` and `Download/MIE Studio`. The row is inserted with
 *   `IS_PENDING = 1`, the bytes are written, the file is **read back and verified**, and only then
 *   is `IS_PENDING` cleared. A failed write deletes the pending row, so an incomplete file is never
 *   visible to a media player.
 * - **The Storage Access Framework** when the artist picks a folder. The document is written,
 *   read back, verified, and deleted if verification fails.
 *
 * A publish is only reported as successful when the bytes that landed at the destination hash to
 * the same value as the verified staged file.
 */
internal object PublicExport {

    class Published(
        val uri: Uri,
        val displayPath: String,
        val verification: ExportVerification
    )

    /** MediaStore publication with pending-row semantics. */
    fun publishToMediaStore(
        context: Context,
        staged: File,
        fileName: String,
        destination: ExportDestination
    ): Published {
        require(destination.isPublic) { "MediaStore publication needs a public destination" }
        val resolver = context.contentResolver
        val collection = MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
        val values = ContentValues().apply {
            put(MediaStore.Audio.Media.DISPLAY_NAME, fileName)
            put(MediaStore.Audio.Media.MIME_TYPE, "audio/wav")
            put(MediaStore.Audio.Media.RELATIVE_PATH, destination.relativePath)
            put(MediaStore.Audio.Media.IS_PENDING, 1)
            put(MediaStore.Audio.Media.TITLE, fileName.substringBeforeLast('.'))
        }
        val uri = resolver.insert(collection, values)
            ?: throw IOException("The media store refused to create ${destination.label}/$fileName")
        try {
            resolver.openOutputStream(uri)?.use { output ->
                staged.inputStream().use { input -> input.copyTo(output) }
            } ?: throw IOException("The media store returned no stream for $fileName")

            val verification = verifyPublished(context, uri, staged)
            if (!verification.ok) {
                throw IOException("Published file did not verify: ${verification.reason}")
            }
            val clear = ContentValues().apply { put(MediaStore.Audio.Media.IS_PENDING, 0) }
            resolver.update(uri, clear, null, null)
            return Published(uri, "${destination.label}/$fileName", verification)
        } catch (e: Throwable) {
            // Never leave a half-written row behind: an incomplete export must not look finished.
            runCatching { resolver.delete(uri, null, null) }
            throw if (e is IOException) e else IOException("Publishing failed: ${e.message}", e)
        }
    }

    /** Storage Access Framework publication into a folder the artist chose. */
    fun publishToTree(context: Context, staged: File, fileName: String, treeUri: Uri): Published {
        val resolver = context.contentResolver
        val directory = DocumentsContract.buildDocumentUriUsingTree(
            treeUri,
            DocumentsContract.getTreeDocumentId(treeUri)
        )
        val documentUri = DocumentsContract.createDocument(
            resolver,
            directory,
            "audio/wav",
            fileName
        ) ?: throw IOException("The chosen folder refused to create $fileName")
        try {
            resolver.openOutputStream(documentUri, "wt")?.use { output ->
                staged.inputStream().use { input -> input.copyTo(output) }
            } ?: throw IOException("The chosen folder returned no stream for $fileName")
            val verification = verifyPublished(context, documentUri, staged)
            if (!verification.ok) throw IOException("Published file did not verify: ${verification.reason}")
            return Published(documentUri, displayName(context, documentUri) ?: fileName, verification)
        } catch (e: Throwable) {
            runCatching { DocumentsContract.deleteDocument(resolver, documentUri) }
            throw if (e is IOException) e else IOException("Publishing failed: ${e.message}", e)
        }
    }

    /**
     * Publication into a document the artist already chose with `ACTION_CREATE_DOCUMENT`. The same
     * read-back verification applies: a document that cannot be read back, or that does not hash to
     * the staged master, is deleted rather than left looking finished.
     */
    fun publishToDocument(context: Context, staged: File, documentUri: Uri): Published {
        val resolver = context.contentResolver
        try {
            resolver.openOutputStream(documentUri, "wt")?.use { output ->
                staged.inputStream().use { input -> input.copyTo(output) }
            } ?: throw IOException("The chosen location returned no stream")
            val verification = verifyPublished(context, documentUri, staged)
            if (!verification.ok) throw IOException("Published file did not verify: ${verification.reason}")
            return Published(documentUri, displayName(context, documentUri) ?: documentUri.lastPathSegment ?: "export.wav", verification)
        } catch (e: Throwable) {
            runCatching { DocumentsContract.deleteDocument(resolver, documentUri) }
            throw if (e is IOException) e else IOException("Publishing failed: ${e.message}", e)
        }
    }

    /**
     * Reads the published bytes back and checks both the WAV shape and the hash against the staged
     * file. This is the step that makes "exported" mean "readable at the destination", not merely
     * "bytes were handed to a stream".
     */
    private fun verifyPublished(context: Context, uri: Uri, staged: File): ExportVerification {
        val copy = File.createTempFile("mie-verify", ".wav", context.cacheDir)
        try {
            context.contentResolver.openInputStream(uri)?.use { input ->
                copy.outputStream().use { output -> input.copyTo(output) }
            } ?: return ExportVerification(false, 0, 0, 0, 0, 0.0, "the destination could not be read back")
            val verification = ExportVerifier.verify(copy)
            if (!verification.ok) return verification
            if (sha256(copy) != sha256(staged)) {
                return ExportVerification(
                    false,
                    verification.bytes,
                    verification.frames,
                    verification.sampleRate,
                    verification.channels,
                    verification.durationMs,
                    "the published bytes differ from the verified master"
                )
            }
            return verification
        } finally {
            copy.delete()
        }
    }

    private fun displayName(context: Context, uri: Uri): String? =
        runCatching {
            context.contentResolver.query(uri, arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null)
                ?.use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
        }.getOrNull()

    fun openIntent(uri: Uri, mimeType: String = "audio/wav"): Intent =
        Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mimeType)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }

    fun shareIntent(uri: Uri, title: String, mimeType: String = "audio/wav"): Intent =
        Intent(Intent.ACTION_SEND).apply {
            type = mimeType
            putExtra(Intent.EXTRA_STREAM, uri)
            putExtra(Intent.EXTRA_SUBJECT, title)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }

    fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val read = input.read(buffer)
                if (read <= 0) break
                digest.update(buffer, 0, read)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}
