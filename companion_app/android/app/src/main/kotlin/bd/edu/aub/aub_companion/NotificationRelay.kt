package bd.edu.aub.aub_companion

import android.app.Notification
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.app.RemoteInput

/**
 * Forwards posted and removed notifications to Flutter and sends replies through the
 * notification's own RemoteInput action, so replies appear in the source app while this
 * app stays out of the message path.
 *
 * Notification access is a user grant in system settings; nothing here bypasses it.
 */
class NotificationRelay : NotificationListenerService() {

    companion object {
        @Volatile
        var sink: ((Map<String, Any?>) -> Unit)? = null

        @Volatile
        private var instance: NotificationRelay? = null

        fun requestReply(key: String, text: String): Boolean {
            val relay = instance ?: return false
            return relay.sendReply(key, text)
        }

        fun startIfConnected(context: Context) {
            val component = ComponentName(context, NotificationRelay::class.java)
            val flat = android.provider.Settings.Secure.getString(
                context.contentResolver, "enabled_notification_listeners"
            ) ?: return
            if (!flat.contains(component.flattenToString()) && !flat.contains(context.packageName)) {
                return
            }
            runCatching {
                NotificationListenerService.requestRebind(component)
            }
        }
    }

    private val replyActions = HashMap<String, Notification.Action>()

    override fun onListenerConnected() {
        instance = this
    }

    override fun onListenerDisconnected() {
        if (instance === this) instance = null
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        val notification = sbn ?: return
        if (notification.packageName == packageName) return

        val extras = notification.notification.extras ?: Bundle()
        val title = (extras.getCharSequence(Notification.EXTRA_TITLE) ?: "").toString()
        val body = (
            extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
                ?: extras.getCharSequence(Notification.EXTRA_TEXT)
                ?: ""
            ).toString()

        val appName = runCatching {
            val info = packageManager.getApplicationInfo(notification.packageName, 0)
            packageManager.getApplicationLabel(info).toString()
        }.getOrDefault(notification.packageName)

        val replyAction = findReplyAction(notification.notification)
        if (replyAction != null) {
            replyActions[notification.key] = replyAction
        } else {
            replyActions.remove(notification.key)
        }

        sink?.invoke(
            mapOf(
                "event" to "posted",
                "key" to notification.key,
                "app" to appName,
                "package" to notification.packageName,
                "title" to title.take(500),
                "text" to body.take(2000),
                "postedAt" to notification.postTime,
                "hasReply" to (replyAction != null),
                "ongoing" to notification.isOngoing,
            )
        )
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification?) {
        val notification = sbn ?: return
        replyActions.remove(notification.key)
        sink?.invoke(mapOf("event" to "removed", "key" to notification.key))
    }

    private fun findReplyAction(notification: Notification): Notification.Action? {
        val actions = notification.actions ?: return null
        return actions.firstOrNull { action ->
            action.remoteInputs?.any { input -> input.resultKey != null } == true
        }
    }

    private fun sendReply(key: String, text: String): Boolean {
        val action = replyActions[key] ?: return false
        val input = action.remoteInputs?.firstOrNull { it.resultKey != null } ?: return false
        return runCatching {
            val intent = Intent()
            val results = Bundle()
            results.putCharSequence(input.resultKey, text)
            RemoteInput.addResultsToIntent(arrayOf(input), intent, results)
            action.actionIntent.send(this, 0, intent)
            true
        }.getOrDefault(false)
    }
}
