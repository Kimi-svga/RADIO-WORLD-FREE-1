package com.denistyazhkin.radio_media_session

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.media3.common.ForwardingPlayer
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.session.DefaultMediaNotificationProvider
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService

@UnstableApi
class RadioPlaybackService : MediaSessionService() {
    private var player: ExoPlayer? = null
    private var mediaSession: MediaSession? = null
    private var currentTitle: String = DEFAULT_TITLE
    private var currentCountry: String = ""
    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onCreate() {
        super.onCreate()
        instance = this
        createNotificationChannel()

        // Fast failure for dead stations, redirects between http/https allowed.
        val httpFactory = DefaultHttpDataSource.Factory()
            .setAllowCrossProtocolRedirects(true)
            .setConnectTimeoutMs(8_000)
            .setReadTimeoutMs(8_000)
            .setUserAgent("RADIO-WORLD-FREE/1.0")
        val exoPlayer = ExoPlayer.Builder(this)
            .setMediaSourceFactory(DefaultMediaSourceFactory(httpFactory))
            // Keep CPU and Wi-Fi awake while streaming with the screen off;
            // otherwise Android may cut the stream after a few minutes.
            .setWakeMode(C.WAKE_MODE_NETWORK)
            .build()
        exoPlayer.setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(C.USAGE_MEDIA)
                .setContentType(C.AUDIO_CONTENT_TYPE_MUSIC)
                .build(),
            true
        )
        // This is a radio app: never decode video or subtitles. TV channels
        // (e.g. KTK TV) carry video, and decoding it without a screen is heavy
        // and can crash MediaCodec / run out of memory.
        exoPlayer.trackSelectionParameters = exoPlayer.trackSelectionParameters
            .buildUpon()
            .setTrackTypeDisabled(C.TRACK_TYPE_VIDEO, true)
            .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true)
            .build()
        // A broken stream must end as a normal error state, never a crash.
        exoPlayer.addListener(object : Player.Listener {
            override fun onPlayerError(error: PlaybackException) {
                Log.w(TAG, "Playback error: ${error.errorCodeName}", error)
                try {
                    exoPlayer.stop()
                    exoPlayer.clearMediaItems()
                } catch (t: Throwable) {
                    Log.w(TAG, "Cleanup after playback error failed", t)
                }
                dispatchCommand(CMD_ERROR)
            }
        })
        // Keep the home screen widget (play/pause icon) in sync with the player.
        exoPlayer.addListener(object : Player.Listener {
            override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) = syncWidget()
            override fun onPlaybackStateChanged(playbackState: Int) = syncWidget()
        })
        player = exoPlayer
        // The session sees the player through SkipForwardingPlayer, which makes
        // Media3 show NEXT / PREVIOUS buttons in the shade and forwards their
        // clicks to the app (Python picks the station).
        val session = MediaSession.Builder(this, SkipForwardingPlayer(exoPlayer)).build()
        mediaSession = session
        // Media notification (station name + play/pause, previous, next) uses
        // our channel and the same id as the first foreground notification, so
        // it simply replaces it. addSession() is required: no MediaController
        // connects to this service, so Media3 would otherwise never build it.
        setMediaNotificationProvider(
            DefaultMediaNotificationProvider.Builder(this)
                .setNotificationIdProvider { NOTIFICATION_ID }
                .setChannelId(CHANNEL_ID)
                .build()
        )
        try {
            addSession(session)
        } catch (t: Throwable) {
            Log.e(TAG, "addSession failed", t)
        }
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? {
        return mediaSession
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // startForegroundService() has a strict Android deadline. Do not wait for
        // ExoPlayer to connect/buffer: an internet radio stream can take several
        // seconds before it reaches STATE_READY. Promote the service immediately.
        try {
            if (intent?.action == ACTION_PLAY) {
                currentTitle = intent.getStringExtra(EXTRA_TITLE)
                    .orEmpty()
                    .ifBlank { DEFAULT_TITLE }
                currentCountry = intent.getStringExtra(EXTRA_COUNTRY).orEmpty().trim()
                promoteToForeground(currentTitle)
                RadioWidgetProvider.saveAndRefresh(this, currentCountry, currentTitle, true)
            }
        } catch (t: Throwable) {
            Log.e(TAG, "promoteToForeground failed", t)
        }

        // MediaSessionService still needs to process its own media-session intents.
        val serviceResult = try {
            super.onStartCommand(intent, flags, startId)
        } catch (t: Throwable) {
            Log.e(TAG, "super.onStartCommand failed", t)
            START_NOT_STICKY
        }

        // No exception from any station/stream may escape and kill the app.
        try {
            when (intent?.action) {
                ACTION_PLAY -> {
                    val url = intent.getStringExtra(EXTRA_URL).orEmpty()
                    if (url.isNotBlank()) {
                        val metadata = MediaMetadata.Builder()
                            .setTitle(currentTitle)
                            .setArtist(currentCountry.ifBlank { "RADIO-WORLD-FREE" })
                            .build()
                        val item = MediaItem.Builder()
                            .setUri(url)
                            .setMediaMetadata(metadata)
                            .build()
                        player?.apply {
                            stop()
                            clearMediaItems()
                            setMediaItem(item)
                            prepare()
                            playWhenReady = true
                        }
                    } else {
                        stopForeground(STOP_FOREGROUND_REMOVE)
                        stopSelf(startId)
                    }
                }
                ACTION_PAUSE -> player?.pause()
                ACTION_STOP -> {
                    player?.apply {
                        pause()
                        stop()
                        clearMediaItems()
                    }
                    stopForeground(STOP_FOREGROUND_REMOVE)
                    RadioWidgetProvider.saveAndRefresh(this, null, null, false)
                    // The startId guard prevents an old STOP command from killing a
                    // newer PLAY command that was delivered to this service.
                    stopSelf(startId)
                }
            }
        } catch (t: Throwable) {
            Log.e(TAG, "Command ${intent?.action} failed", t)
            try {
                player?.stop()
                player?.clearMediaItems()
            } catch (_: Throwable) {
            }
            dispatchCommand(CMD_ERROR)
        }
        return serviceResult
    }


    /**
     * A radio stream is a single live item, so ExoPlayer never reports that it can
     * skip. This wrapper advertises the skip commands and, instead of seeking,
     * sends "next" / "previous" to the app, which owns the station list.
     */
    private inner class SkipForwardingPlayer(wrapped: Player) : ForwardingPlayer(wrapped) {
        override fun getAvailableCommands(): Player.Commands {
            return super.getAvailableCommands().buildUpon()
                .addAll(
                    Player.COMMAND_SEEK_TO_NEXT,
                    Player.COMMAND_SEEK_TO_PREVIOUS,
                    Player.COMMAND_SEEK_TO_NEXT_MEDIA_ITEM,
                    Player.COMMAND_SEEK_TO_PREVIOUS_MEDIA_ITEM
                )
                .build()
        }

        override fun isCommandAvailable(command: Int): Boolean {
            return getAvailableCommands().contains(command)
        }

        override fun seekToNext() = dispatchCommand(CMD_NEXT)
        override fun seekToNextMediaItem() = dispatchCommand(CMD_NEXT)
        override fun seekToPrevious() = dispatchCommand(CMD_PREVIOUS)
        override fun seekToPreviousMediaItem() = dispatchCommand(CMD_PREVIOUS)
    }

    private fun syncWidget() {
        try {
            val p = player ?: return
            val playing = p.playWhenReady && p.playbackState != Player.STATE_IDLE
            RadioWidgetProvider.saveAndRefresh(this, null, null, playing)
        } catch (t: Throwable) {
            Log.w(TAG, "Widget sync failed", t)
        }
    }

    private fun dispatchCommand(command: String) {
        mainHandler.post { commandListener?.invoke(command) }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Radio playback",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Background playback for RADIO-WORLD-FREE"
                setShowBadge(false)
            }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun promoteToForeground(title: String) {
        val launchIntent = packageManager.getLaunchIntentForPackage(packageName)
        val contentIntent = launchIntent?.let {
            PendingIntent.getActivity(
                this,
                0,
                it,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
        }

        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }

        val notification = builder
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(title)
            .setContentText("Радио играет в фоновом режиме")
            .setCategory(Notification.CATEGORY_SERVICE)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .apply { if (contentIntent != null) setContentIntent(contentIntent) }
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    override fun onDestroy() {
        instance = null
        RadioWidgetProvider.saveAndRefresh(this, null, null, false)
        // Release both objects independently; do not skip ExoPlayer release if
        // MediaSession creation failed for any reason.
        mediaSession?.release()
        mediaSession = null
        player?.release()
        player = null
        super.onDestroy()
    }

    companion object {
        const val ACTION_PLAY = "com.denistyazhkin.radio_media_session.PLAY"
        const val ACTION_PAUSE = "com.denistyazhkin.radio_media_session.PAUSE"
        const val ACTION_STOP = "com.denistyazhkin.radio_media_session.STOP"
        const val EXTRA_URL = "stream_url"
        const val EXTRA_TITLE = "station_title"
        private const val CHANNEL_ID = "radio_world_free_playback"
        const val CMD_NEXT = "next"
        const val CMD_PREVIOUS = "previous"
        const val CMD_ERROR = "error"
        /** Widget PLAY/PAUSE button: the app decides (pause, resume or start). */
        const val CMD_TOGGLE = "toggle"
        const val EXTRA_COUNTRY = "station_country"

        /** The running service (null when stopped); used by the widget. */
        @Volatile
        var instance: RadioPlaybackService? = null
        private const val TAG = "RadioPlaybackService"
        private const val NOTIFICATION_ID = 1001

        /** Set by the Flutter plugin while the app UI/engine is alive. */
        @Volatile
        var commandListener: ((String) -> Unit)? = null
        private const val DEFAULT_TITLE = "RADIO-WORLD-FREE"
    }
}
