package io.github.zzz9269.hanzi;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import java.util.Collections;

/**
 * The app itself: 漢字音庫 full screen in a WebView, no browser around it.
 * Links inside the site stay here; anything else (Wiktionary, GitHub …) opens
 * in the browser. The page's speech buttons are routed to Android's own
 * text-to-speech by {@link Speech}, since a WebView has no voices of its own.
 */
public class MainActivity extends Activity {
    private WebView web;
    private Speech speech;
    private boolean shimAtStart;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        DailyWidget.refreshAll(this);
        web = new WebView(this);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        // the Min and Teochew players start the next syllable from code
        s.setMediaPlaybackRequiresUserGesture(false);

        speech = new Speech(this, web);
        web.addJavascriptInterface(speech, "AndroidTTS");
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            WebViewCompat.addDocumentStartJavaScript(web, Speech.SHIM,
                    Collections.singleton("https://zzz9269.github.io"));
            shimAtStart = true;
        }
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (isOurs(u)) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));
                } catch (ActivityNotFoundException ignored) {
                    // no app for that link
                }
                return true;
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                if (!shimAtStart) view.evaluateJavascript(Speech.SHIM, null);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                speech.pushVoices();
            }
        });

        if (savedInstanceState != null) web.restoreState(savedInstanceState);
        else web.loadUrl(target(getIntent()));
    }

    static boolean isOurs(Uri u) {
        return u != null && "zzz9269.github.io".equals(u.getHost())
                && u.getPath() != null && u.getPath().startsWith("/hanzi-sound-library");
    }

    /** The page an intent asks for (a widget tap carries one), else the home page. */
    private static String target(Intent i) {
        Uri u = i == null ? null : i.getData();
        return isOurs(u) ? u.toString() : DailyWidget.SITE;
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (intent.getData() != null) web.loadUrl(target(intent));
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onPause() {
        speech.stop();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        speech.shutdown();
        web.destroy();
        super.onDestroy();
    }
}
