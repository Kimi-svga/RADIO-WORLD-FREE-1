package com.denistyazhkin.radio_media_session

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.widget.RemoteViews

/**
 * 4x1 home screen widget: country, station name and PREVIOUS / PLAY-PAUSE / NEXT.
 *
 * The buttons do not touch the player directly: they are forwarded to the app
 * (Python), exactly like the notification buttons, because the app owns the
 * station list and the "no internet" logic. If the app engine is not running,
 * the app is opened instead.
 */
class RadioWidgetProvider : AppWidgetProvider() {

    override fun onUpdate(context: Context, manager: AppWidgetManager, appWidgetIds: IntArray) {
        for (id in appWidgetIds) {
            try {
                manager.updateAppWidget(id, buildViews(context))
            } catch (t: Throwable) {
                Log.w(TAG, "Widget update failed", t)
            }
        }
    }

    override fun onReceive(context: Context, intent: Intent) {
        // Handles the standard APPWIDGET_* actions (calls onUpdate etc.).
        super.onReceive(context, intent)
        when (intent.action) {
            ACTION_PREVIOUS -> sendCommand(context, RadioPlaybackService.CMD_PREVIOUS)
            ACTION_NEXT -> sendCommand(context, RadioPlaybackService.CMD_NEXT)
            ACTION_TOGGLE -> sendCommand(context, RadioPlaybackService.CMD_TOGGLE)
        }
    }

    companion object {
        private const val TAG = "RadioWidget"
        private const val PREFS = "radio_widget_state"
        private const val KEY_COUNTRY = "country"
        private const val KEY_TITLE = "title"
        private const val KEY_PLAYING = "playing"

        const val ACTION_PREVIOUS = "com.denistyazhkin.radio_media_session.WIDGET_PREVIOUS"
        const val ACTION_NEXT = "com.denistyazhkin.radio_media_session.WIDGET_NEXT"
        const val ACTION_TOGGLE = "com.denistyazhkin.radio_media_session.WIDGET_TOGGLE"

        /** Remember what to show and redraw every placed widget. */
        fun saveAndRefresh(context: Context, country: String?, title: String?, playing: Boolean?) {
            try {
                val editor = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                if (country != null) editor.putString(KEY_COUNTRY, country)
                if (title != null) editor.putString(KEY_TITLE, title)
                if (playing != null) editor.putBoolean(KEY_PLAYING, playing)
                editor.apply()
                refresh(context)
            } catch (t: Throwable) {
                Log.w(TAG, "saveAndRefresh failed", t)
            }
        }

        fun refresh(context: Context) {
            try {
                val manager = AppWidgetManager.getInstance(context)
                val ids = manager.getAppWidgetIds(ComponentName(context, RadioWidgetProvider::class.java))
                if (ids.isEmpty()) return
                manager.updateAppWidget(ids, buildViews(context))
            } catch (t: Throwable) {
                Log.w(TAG, "refresh failed", t)
            }
        }

        private fun buildViews(context: Context): RemoteViews {
            val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            val country = prefs.getString(KEY_COUNTRY, "").orEmpty()
            val title = prefs.getString(KEY_TITLE, "").orEmpty()
            // After the process was killed the saved flag can be stale.
            val playing = prefs.getBoolean(KEY_PLAYING, false) && RadioPlaybackService.instance != null

            val views = RemoteViews(context.packageName, R.layout.radio_widget)
            views.setTextViewText(
                R.id.radio_widget_country,
                country.ifBlank { "RADIO-WORLD-FREE" }
            )
            views.setTextViewText(
                R.id.radio_widget_station,
                title.ifBlank { "Tap play to start" }
            )
            views.setImageViewResource(
                R.id.radio_widget_play,
                if (playing) android.R.drawable.ic_media_pause else android.R.drawable.ic_media_play
            )

            views.setOnClickPendingIntent(R.id.radio_widget_prev, broadcast(context, ACTION_PREVIOUS, 1))
            views.setOnClickPendingIntent(R.id.radio_widget_play, broadcast(context, ACTION_TOGGLE, 2))
            views.setOnClickPendingIntent(R.id.radio_widget_next, broadcast(context, ACTION_NEXT, 3))

            // Tapping the texts / background opens the app.
            context.packageManager.getLaunchIntentForPackage(context.packageName)?.let { launch ->
                val open = PendingIntent.getActivity(
                    context,
                    4,
                    launch,
                    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
                )
                views.setOnClickPendingIntent(R.id.radio_widget_root, open)
                views.setOnClickPendingIntent(R.id.radio_widget_country, open)
                views.setOnClickPendingIntent(R.id.radio_widget_station, open)
            }
            return views
        }

        private fun broadcast(context: Context, action: String, requestCode: Int): PendingIntent {
            val intent = Intent(context, RadioWidgetProvider::class.java).setAction(action)
            return PendingIntent.getBroadcast(
                context,
                requestCode,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
        }

        private fun sendCommand(context: Context, command: String) {
            val listener = RadioPlaybackService.commandListener
            if (listener != null) {
                Handler(Looper.getMainLooper()).post {
                    try {
                        listener.invoke(command)
                    } catch (t: Throwable) {
                        Log.w(TAG, "Command $command failed", t)
                    }
                }
            } else {
                openApp(context)
            }
        }

        /** The app engine is not running: bring the app up so the user can pick a station. */
        private fun openApp(context: Context) {
            try {
                context.packageManager.getLaunchIntentForPackage(context.packageName)?.let {
                    it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    context.startActivity(it)
                }
            } catch (t: Throwable) {
                Log.w(TAG, "Cannot open the app from the widget", t)
            }
        }
    }
}
