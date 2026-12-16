package com.denistyazhkin.radio_media_session

import android.app.Activity
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.PluginRegistry

class RadioMediaSessionPlugin : FlutterPlugin, MethodChannel.MethodCallHandler,
    ActivityAware, PluginRegistry.RequestPermissionsResultListener {
    private lateinit var appContext: Context
    private lateinit var channel: MethodChannel
    private var activityBinding: ActivityPluginBinding? = null
    private var activity: Activity? = null
    private var pendingPermissionResult: MethodChannel.Result? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        appContext = binding.applicationContext
        channel = MethodChannel(binding.binaryMessenger, "radio_media_session")
        channel.setMethodCallHandler(this)
        // Notification NEXT / PREVIOUS clicks -> Dart -> Python.
        RadioPlaybackService.commandListener = { command ->
            try {
                channel.invokeMethod("onMediaCommand", mapOf("command" to command))
            } catch (_: Throwable) {
                // Engine may be detached; never crash the service for that.
            }
        }
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        try {
            when (call.method) {
                "play" -> {
                    val url = call.argument<String>("url")?.trim().orEmpty()
                    val title = call.argument<String>("title")?.trim().orEmpty()
                    val country = call.argument<String>("country")?.trim().orEmpty()
                    if (url.isEmpty()) {
                        result.error("invalid_url", "Stream URL is empty.", null)
                        return
                    }
                    val intent = Intent(appContext, RadioPlaybackService::class.java).apply {
                        action = RadioPlaybackService.ACTION_PLAY
                        putExtra(RadioPlaybackService.EXTRA_URL, url)
                        putExtra(RadioPlaybackService.EXTRA_TITLE, title.ifEmpty { "RADIO-WORLD-FREE" })
                        putExtra(RadioPlaybackService.EXTRA_COUNTRY, country)
                    }
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        appContext.startForegroundService(intent)
                    } else {
                        appContext.startService(intent)
                    }
                    result.success(null)
                }
                "pause" -> {
                    sendServiceAction(RadioPlaybackService.ACTION_PAUSE)
                    result.success(null)
                }
                "stop" -> {
                    sendServiceAction(RadioPlaybackService.ACTION_STOP)
                    result.success(null)
                }
                "request_notification_permission" -> requestNotificationPermission(result)
                "notifications_enabled" -> result.success(areNotificationsEnabled())
                "open_notification_settings" -> {
                    openNotificationSettings()
                    result.success(null)
                }
                else -> result.notImplemented()
            }
        } catch (error: Throwable) {
            result.error("radio_media_session_error", error.message, null)
        }
    }

    private fun areNotificationsEnabled(): Boolean {
        return try {
            val manager = appContext.getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) manager.areNotificationsEnabled() else true
        } catch (_: Throwable) {
            true
        }
    }

    /** Android 13+: ask the user "Allow notifications?" (no-op on older versions). */
    private fun requestNotificationPermission(result: MethodChannel.Result) {
        if (Build.VERSION.SDK_INT < 33) {
            result.success("not_required")
            return
        }
        val act = activity
        if (act == null) {
            result.success("no_activity")
            return
        }
        if (act.checkSelfPermission(NOTIFICATION_PERMISSION) == PackageManager.PERMISSION_GRANTED) {
            result.success("granted")
            return
        }
        if (pendingPermissionResult != null) {
            result.success("busy")
            return
        }
        pendingPermissionResult = result
        act.requestPermissions(arrayOf(NOTIFICATION_PERMISSION), PERMISSION_REQUEST_CODE)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ): Boolean {
        if (requestCode != PERMISSION_REQUEST_CODE) return false
        val pending = pendingPermissionResult
        pendingPermissionResult = null
        val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
        pending?.success(if (granted) "granted" else "denied")
        return true
    }

    private fun openNotificationSettings() {
        val intent = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).apply {
            putExtra(Settings.EXTRA_APP_PACKAGE, appContext.packageName)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        appContext.startActivity(intent)
    }

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        activityBinding = binding
        activity = binding.activity
        binding.addRequestPermissionsResultListener(this)
    }

    override fun onDetachedFromActivityForConfigChanges() {
        activityBinding?.removeRequestPermissionsResultListener(this)
        activityBinding = null
        activity = null
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        onAttachedToActivity(binding)
    }

    override fun onDetachedFromActivity() {
        onDetachedFromActivityForConfigChanges()
    }

    private fun sendServiceAction(action: String) {
        val intent = Intent(appContext, RadioPlaybackService::class.java).apply {
            this.action = action
        }
        appContext.startService(intent)
    }

    companion object {
        private const val NOTIFICATION_PERMISSION = "android.permission.POST_NOTIFICATIONS"
        private const val PERMISSION_REQUEST_CODE = 41017
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        RadioPlaybackService.commandListener = null
        channel.setMethodCallHandler(null)
    }
}
