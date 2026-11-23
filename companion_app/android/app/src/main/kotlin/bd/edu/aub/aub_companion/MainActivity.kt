package bd.edu.aub.aub_companion

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.webkit.MimeTypeMap
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.util.concurrent.Executors

class MainActivity : FlutterActivity() {

    companion object {
        private const val CHANNEL = "aub/native"
        private const val EVENTS = "aub/notifications"
        private const val REQUEST_PICK = 4101
        private const val REQUEST_SAVE = 4102
    }

    private val io = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private var channel: MethodChannel? = null
    private var pendingPick: MethodChannel.Result? = null
    private var pendingSave: MethodChannel.Result? = null
    private var pendingSaveSource: File? = null
    private var pendingShare: Map<String, Any?>? = null
    private var eventSink: EventChannel.EventSink? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val messenger = flutterEngine.dartExecutor.binaryMessenger

        channel = MethodChannel(messenger, CHANNEL).also { it.setMethodCallHandler(::onMethodCall) }

        EventChannel(messenger, EVENTS).setStreamHandler(object : EventChannel.StreamHandler {
            override fun onListen(arguments: Any?, sink: EventChannel.EventSink?) {
                eventSink = sink
                NotificationRelay.sink = { event -> main.post { eventSink?.success(event) } }
            }

            override fun onCancel(arguments: Any?) {
                NotificationRelay.sink = null
                eventSink = null
            }
        })

        readShare(intent)?.let { pendingShare = it }
        NotificationRelay.startIfConnected(this)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        readShare(intent)?.let { share ->
            val target = channel
            if (target == null) pendingShare = share else target.invokeMethod("onShare", share)
        }
    }

    override fun onResume() {
        super.onResume()
        NotificationRelay.startIfConnected(this)
    }

    // -- method channel ----------------------------------------------------

    private fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "deviceName" -> result.success(Build.MODEL ?: "Android device")
            "filesDir" -> result.success(filesDir.absolutePath)
            "takeShare" -> {
                result.success(pendingShare)
                pendingShare = null
            }
            "setClipboard" -> result.success(setClipboard(call.argument<String>("text")))
            "getClipboard" -> result.success(getClipboard())
            "shareText" -> {
                val text = call.argument<String>("text").orEmpty()
                if (text.isBlank()) {
                    result.success(false)
                } else {
                    val send = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        putExtra(Intent.EXTRA_TEXT, text)
                    }
                    startActivity(Intent.createChooser(send, "Share with"))
                    result.success(true)
                }
            }
            "hasNotificationAccess" -> result.success(hasNotificationAccess())
            "openNotificationSettings" -> {
                startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                result.success(true)
            }
            "replyToNotification" -> {
                val key = call.argument<String>("key").orEmpty()
                val text = call.argument<String>("text").orEmpty()
                result.success(NotificationRelay.requestReply(key, text))
            }
            "pickFiles" -> {
                if (pendingPick != null) {
                    result.error("busy", "A file picker is already open", null)
                    return
                }
                pendingPick = result
                val pick = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                    putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                }
                startActivityForResult(pick, REQUEST_PICK)
            }
            "saveToDownloads" -> {
                if (pendingSave != null) {
                    result.error("busy", "A save dialog is already open", null)
                    return
                }
                val path = call.argument<String>("path").orEmpty()
                val source = File(path)
                if (!source.isFile) {
                    result.error("missing", "That file is no longer available", null)
                    return
                }
                pendingSave = result
                pendingSaveSource = source
                val name = call.argument<String>("name") ?: source.name
                val save = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = mimeOf(name)
                    putExtra(Intent.EXTRA_TITLE, name)
                }
                startActivityForResult(save, REQUEST_SAVE)
            }
            "saveToken" -> {
                Vault.save(this, call.argument<String>("value").orEmpty())
                result.success(true)
            }
            "loadToken" -> result.success(Vault.load(this))
            "clearToken" -> {
                Vault.clear(this)
                result.success(true)
            }
            "deleteFile" -> {
                val file = File(call.argument<String>("path").orEmpty())
                result.success(file.delete())
            }
            else -> result.notImplemented()
        }
    }

    // -- activity results --------------------------------------------------

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        when (requestCode) {
            REQUEST_PICK -> {
                val reply = pendingPick ?: return
                pendingPick = null
                if (resultCode != Activity.RESULT_OK || data == null) {
                    reply.success(emptyList<Map<String, Any?>>())
                    return
                }
                val uris = mutableListOf<Uri>()
                data.clipData?.let { clip ->
                    for (index in 0 until clip.itemCount) uris.add(clip.getItemAt(index).uri)
                }
                data.data?.let { uris.add(it) }
                io.execute {
                    val copied = mutableListOf<Map<String, Any?>>()
                    for (uri in uris) {
                        copyIntoCache(uri)?.let { copied.add(it) }
                    }
                    main.post { reply.success(copied) }
                }
            }
            REQUEST_SAVE -> {
                val reply = pendingSave ?: return
                val source = pendingSaveSource
                pendingSave = null
                pendingSaveSource = null
                val target = data?.data
                if (resultCode != Activity.RESULT_OK || target == null || source == null) {
                    reply.success(null)
                    return
                }
                io.execute {
                    val name = runCatching {
                        contentResolver.openOutputStream(target)?.use { output ->
                            source.inputStream().use { input -> input.copyTo(output, 64 * 1024) }
                        }
                        source.name
                    }.getOrNull()
                    main.post { reply.success(name) }
                }
            }
        }
    }

    // -- helpers -----------------------------------------------------------

    private fun copyIntoCache(uri: Uri): Map<String, Any?>? = runCatching {
        val name = displayName(uri)
        val directory = File(cacheDir, "share").apply { mkdirs() }
        val target = File(directory, safeName(name))
        contentResolver.openInputStream(uri)?.use { input ->
            target.outputStream().use { output -> input.copyTo(output, 64 * 1024) }
        } ?: return null
        mapOf("name" to target.name, "path" to target.absolutePath, "size" to target.length())
    }.getOrNull()

    private fun displayName(uri: Uri): String {
        val projection = arrayOf(android.provider.OpenableColumns.DISPLAY_NAME)
        contentResolver.query(uri, projection, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val index = cursor.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME)
                if (index >= 0) cursor.getString(index)?.let { return it }
            }
        }
        return uri.lastPathSegment?.substringAfterLast('/') ?: "shared-file"
    }

    private fun safeName(name: String): String {
        val base = name.substringAfterLast('/').substringAfterLast('\\').trim()
        val cleaned = base.filter { it >= ' ' && it !in "<>:\"|?*" }.trimStart('.')
        return (if (cleaned.isEmpty()) "shared-file" else cleaned).take(200)
    }

    private fun mimeOf(name: String): String {
        val extension = name.substringAfterLast('.', "").lowercase()
        return MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension)
            ?: "application/octet-stream"
    }

    private fun setClipboard(text: String?): Boolean = runCatching {
        if (text.isNullOrEmpty()) return false
        val manager = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        manager.setPrimaryClip(ClipData.newPlainText("AUB Companion", text))
        true
    }.getOrDefault(false)

    private fun getClipboard(): String? = runCatching {
        val manager = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val clip = manager.primaryClip ?: return null
        if (clip.itemCount == 0) return null
        clip.getItemAt(0).coerceToText(this)?.toString()
    }.getOrNull()

    private fun hasNotificationAccess(): Boolean {
        val flat = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        return flat.split(":").any { entry ->
            entry.substringBefore("/") == packageName
        }
    }

    private fun readShare(intent: Intent?): Map<String, Any?>? {
        if (intent == null) return null
        return when (intent.action) {
            Intent.ACTION_SEND -> {
                val text = intent.getStringExtra(Intent.EXTRA_TEXT)
                if (!text.isNullOrBlank()) {
                    mapOf("kind" to "text", "text" to text)
                } else {
                    val uri = intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
                    if (uri != null) {
                        io.execute {
                            copyIntoCache(uri)?.let { copied ->
                                val payload = mapOf(
                                    "kind" to "file",
                                    "name" to copied["name"],
                                    "path" to copied["path"],
                                    "size" to copied["size"],
                                )
                                main.post {
                                    val target = channel
                                    if (target == null) pendingShare = payload
                                    else target.invokeMethod("onShare", payload)
                                }
                            }
                        }
                    }
                    null
                }
            }
            Intent.ACTION_VIEW -> intent.data?.toString()?.let { mapOf("kind" to "url", "text" to it) }
            else -> null
        }
    }
}
