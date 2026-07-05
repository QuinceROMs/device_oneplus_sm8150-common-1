// SPDX-License-Identifier: Apache-2.0
package com.shadov.dtsx;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.media.AudioManager;
import android.media.AudioPlaybackConfiguration;
import android.media.audiofx.AudioEffect;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.UserHandle;
import android.util.Log;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/** Owned by DtsService. Session zero is reserved for its parameter controller. */
public final class MusicSessions extends AudioManager.AudioPlaybackCallback {
    private static final UUID TYPE = UUID.fromString("1d4033c0-8557-11df-9f2d-0002a5d5c51b");
    private static final UUID DTS = UUID.fromString("146edfc0-7ed2-11e4-80eb-0002a5d5c51b");

    private final Map<Integer, AudioEffect> effects = new HashMap<>();
    private final AudioManager audio;
    private boolean closed;

    public MusicSessions(Context context) {
        audio = context.getSystemService(AudioManager.class);
        audio.registerAudioPlaybackCallback(this, new Handler(Looper.getMainLooper()));
        // The user can turn DTS on in the middle of a track.
        onPlaybackConfigChanged(audio.getActivePlaybackConfigurations());
    }

    @Override
    public void onPlaybackConfigChanged(List<AudioPlaybackConfiguration> players) {
        if (closed) return;
        Set<Integer> active = new HashSet<>();
        for (AudioPlaybackConfiguration player : players) {
            int id = player.getSessionId();
            if (id > 0 && player.isActive()
                    && Process.myUserHandle().equals(UserHandle.getUserHandleForUid(player.getClientUid()))
                    && player.getAudioAttributes().getVolumeControlStream() == AudioManager.STREAM_MUSIC) {
                active.add(id);
            }
        }
        effects.entrySet().removeIf(entry -> {
            if (active.contains(entry.getKey())) return false;
            entry.getValue().release();
            return true;
        });
        for (int id : active) {
            if (!effects.containsKey(id)) attach(id);
        }
    }

    private void attach(int id) {
        AudioEffect effect = null;
        try {
            effect = AudioEffect.class.getConstructor(UUID.class, UUID.class, int.class, int.class)
                    .newInstance(TYPE, DTS, 0, id);
            int status = effect.setEnabled(true);
            if (status == AudioEffect.SUCCESS) {
                effects.put(id, effect);
                return;
            }
            Log.w("DTSX", "Cannot enable session " + id + ", status " + status);
        } catch (ReflectiveOperationException | RuntimeException e) {
            Log.w("DTSX", "Cannot attach to session " + id, e);
        }
        if (effect != null) effect.release();
    }

    public void close() {
        closed = true;
        audio.unregisterAudioPlaybackCallback(this);
        for (AudioEffect effect : effects.values()) effect.release();
        effects.clear();
    }

    public static final class Boot extends BroadcastReceiver {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())
                    && context.getSharedPreferences("dtsx_state", 0).getBoolean("master", false)) {
                context.startForegroundService(new Intent().setClassName(context, "com.shadov.dtsx.DtsService"));
            }
        }
    }
}
