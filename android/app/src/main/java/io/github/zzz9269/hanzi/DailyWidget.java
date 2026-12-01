package io.github.zzz9269.hanzi;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.TimeZone;

/**
 * Home-screen widget: the web app's character of the day.
 *
 * The site publishes data/daily.json, one row per common character
 * (char, Mandarin, Cantonese, meaning). Today's row is
 * days[(localDay * 7919) % days.length], the same pick the home page makes, so
 * the widget and the app always agree. The list is cached on the phone and
 * re-fetched weekly, so the widget keeps working offline.
 */
public class DailyWidget extends AppWidgetProvider {
    static final String SITE = "https://zzz9269.github.io/hanzi-sound-library/";
    private static final String DAILY_URL = SITE + "data/daily.json";
    private static final long WEEK = 7L * 86_400_000L;

    @Override
    public void onUpdate(Context ctx, AppWidgetManager mgr, int[] ids) {
        refresh(ctx, mgr, ids);
    }

    @Override
    public void onReceive(Context ctx, Intent intent) {
        String a = intent.getAction();
        if (Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)) {
            // the app was updated: drop the saved list so the newest is fetched now
            new File(ctx.getApplicationContext().getFilesDir(), "daily-v3.json").delete();
        }
        if (Intent.ACTION_TIMEZONE_CHANGED.equals(a) || Intent.ACTION_TIME_CHANGED.equals(a)
                || Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)) {
            refreshAll(ctx);
            return;
        }
        super.onReceive(ctx, intent);
    }

    static void refreshAll(Context ctx) {
        AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
        int[] ids = mgr.getAppWidgetIds(new ComponentName(ctx, DailyWidget.class));
        if (ids.length > 0) refresh(ctx, mgr, ids);
    }

    private static void refresh(Context ctx, AppWidgetManager mgr, int[] ids) {
        Context app = ctx.getApplicationContext();
        // bump the name when the list changes so much that an installed widget
        // shouldn't wait a week for it: v2 added example words, v3 the
        // harder words for native speakers (the old file is deleted)
        File cache = new File(app.getFilesDir(), "daily-v3.json");
        new File(app.getFilesDir(), "daily-v2.json").delete();
        draw(app, mgr, ids, cache);                       // show what we have now
        scheduleMidnight(app);
        if (cache.exists() && System.currentTimeMillis() - cache.lastModified() < WEEK) return;
        new Thread(() -> {
            try {
                byte[] body = fetch(DAILY_URL);
                new JSONObject(new String(body, StandardCharsets.UTF_8)).getJSONArray("days");
                File tmp = new File(app.getFilesDir(), "daily.json.tmp");
                try (FileOutputStream out = new FileOutputStream(tmp)) { out.write(body); }
                if (!tmp.renameTo(cache)) { cache.delete(); tmp.renameTo(cache); }
                draw(app, mgr, ids, cache);
            } catch (Exception ignored) {
                // offline: keep showing the cached list (or the placeholder)
            }
        }).start();
    }

    private static byte[] fetch(String url) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(10_000);
        c.setReadTimeout(20_000);
        try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[16384];
            for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
            return out.toByteArray();
        } finally {
            c.disconnect();
        }
    }

    /** Opens a page of the site inside this app (MainActivity), not the browser. */
    private static Intent inApp(Context ctx, Uri page) {
        return new Intent(ctx, MainActivity.class).setAction(Intent.ACTION_VIEW).setData(page)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }

    /** Days since 1970-01-01, counted at local midnight (as the web app does). */
    static long localDay() {
        long now = System.currentTimeMillis();
        return Math.floorDiv(now + TimeZone.getDefault().getOffset(now), 86_400_000L);
    }

    private static void draw(Context ctx, AppWidgetManager mgr, int[] ids, File cache) {
        String ch = "音", readings = "", meaning = "Connect to the internet once to load the characters.";
        Uri open = Uri.parse(SITE);
        String[] words = new String[3], wordLines = {"", "", ""};
        try {
            if (cache.exists()) {
                JSONArray days = new JSONObject(new String(Files.readAllBytes(cache.toPath()),
                        StandardCharsets.UTF_8)).getJSONArray("days");
                if (days.length() > 0) {
                    JSONArray row = days.getJSONArray((int) ((localDay() * 7919L) % days.length()));
                    ch = row.getString(0);
                    String p = row.optString(1), j = row.optString(2);
                    readings = p.isEmpty() ? j : (j.isEmpty() ? p : p + "  ·  " + j);
                    meaning = row.optString(3);
                    open = Uri.parse(SITE + "#/zh/" + Uri.encode(ch));
                    JSONArray ws = row.optJSONArray(4);
                    for (int k = 0; ws != null && k < Math.min(3, ws.length()); k++) {
                        JSONArray w = ws.getJSONArray(k);
                        words[k] = w.getString(0);
                        wordLines[k] = w.getString(0) + "  " + w.optString(1) + " · " + w.optString(2);
                    }
                }
            }
        } catch (Exception ignored) {
            // a damaged cache: show the placeholder and re-fetch next time
            cache.delete();
        }
        Intent view = inApp(ctx, open);
        PendingIntent tap = PendingIntent.getActivity(ctx, 0, view,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        int[] wordIds = {R.id.word1, R.id.word2, R.id.word3};
        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget);
            v.setTextViewText(R.id.glyph, ch);
            v.setTextViewText(R.id.readings, readings);
            v.setTextViewText(R.id.meaning, meaning);
            v.setOnClickPendingIntent(R.id.root, tap);
            // each word opens its phrase page in the web app
            for (int k = 0; k < 3; k++) {
                v.setTextViewText(wordIds[k], wordLines[k]);
                v.setViewVisibility(wordIds[k], words[k] == null ? android.view.View.GONE : android.view.View.VISIBLE);
                if (words[k] != null) {
                    Intent wi = inApp(ctx, Uri.parse(SITE + "#/zh/" + Uri.encode(words[k])));
                    v.setOnClickPendingIntent(wordIds[k], PendingIntent.getActivity(ctx, 10 + k, wi,
                            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
                }
            }
            // the Pleco button looks up today's character in Pleco
            Intent pi = new Intent(ctx, PlecoActivity.class).putExtra(PlecoActivity.EXTRA_WORD, ch)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            v.setOnClickPendingIntent(R.id.pleco, PendingIntent.getActivity(ctx, 20, pi,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
            mgr.updateAppWidget(id, v);
        }
    }

    /** Redraw just after the next local midnight (inexact: no special permission). */
    private static void scheduleMidnight(Context ctx) {
        long now = System.currentTimeMillis();
        long offset = TimeZone.getDefault().getOffset(now);
        long next = (localDay() + 1) * 86_400_000L - offset + 60_000L;
        Intent i = new Intent(ctx, DailyWidget.class).setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE);
        i.putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, AppWidgetManager.getInstance(ctx)
                .getAppWidgetIds(new ComponentName(ctx, DailyWidget.class)));
        PendingIntent pi = PendingIntent.getBroadcast(ctx, 1, i,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        AlarmManager am = ctx.getSystemService(AlarmManager.class);
        if (am != null) am.set(AlarmManager.RTC, next, pi);
    }
}
