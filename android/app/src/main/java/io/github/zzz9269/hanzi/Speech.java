package io.github.zzz9269.hanzi;

import android.content.Context;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Locale;
import java.util.Set;

/**
 * Android's text-to-speech behind the page's speechSynthesis calls. A WebView
 * has no speech voices, so {@link #SHIM} replaces window.speechSynthesis with
 * a small stand-in that calls this class ("AndroidTTS"); start / end events
 * come back through window.__ttsEvent. Voices are reported with web-style
 * language tags (Cantonese "yue" → zh-HK) so web/js/audio.js picks them as it
 * would in a browser.
 */
class Speech extends UtteranceProgressListener {
    static final String SHIM = "(() => {\n"
            + "  if (!window.AndroidTTS || window.__ttsShim) return;\n"
            + "  window.__ttsShim = true;\n"
            + "  let voices = [], seq = 0;\n"
            + "  const listeners = {}, utt = {};\n"
            + "  class Utterance { constructor(t) { this.text = t || ''; this.lang = ''; this.voice = null;"
            + " this.rate = 1; this.pitch = 1; this.onstart = this.onend = this.onerror = null; } }\n"
            + "  const fire = (f) => { try { f && f({}); } catch (e) { console.error(e); } };\n"
            + "  const ss = {\n"
            + "    speaking: false, pending: false, paused: false, onvoiceschanged: null,\n"
            + "    getVoices: () => voices,\n"
            + "    speak(u) { const id = 'u' + (++seq); utt[id] = u;"
            + " AndroidTTS.speak(id, u.text, (u.voice && u.voice.lang) || u.lang || '', (u.voice && u.voice.name) || '', u.rate || 1); },\n"
            + "    cancel() { AndroidTTS.stop(); for (const id of Object.keys(utt)) { const u = utt[id]; delete utt[id]; fire(u.onend); } },\n"
            + "    pause() {}, resume() {},\n"
            + "    addEventListener(t, f) { (listeners[t] = listeners[t] || []).push(f); },\n"
            + "    removeEventListener(t, f) { listeners[t] = (listeners[t] || []).filter((g) => g !== f); },\n"
            + "  };\n"
            + "  window.__ttsVoices = (list) => {\n"
            + "    voices = list.map((v) => ({ name: v.name, lang: v.lang, localService: v.local, default: false, voiceURI: v.name }));\n"
            + "    (listeners.voiceschanged || []).forEach(fire); fire(ss.onvoiceschanged);\n"
            + "  };\n"
            + "  window.__ttsEvent = (id, kind) => {\n"
            + "    const u = utt[id]; if (!u) return;\n"
            + "    if (kind === 'start') { fire(u.onstart); return; }\n"
            + "    delete utt[id]; fire(kind === 'end' ? u.onend : (u.onerror || u.onend));\n"
            + "  };\n"
            + "  Object.defineProperty(window, 'speechSynthesis', { value: ss, configurable: true });\n"
            + "  window.SpeechSynthesisUtterance = Utterance;\n"
            + "  try { voices = JSON.parse(AndroidTTS.voices()).map((v) => ({ name: v.name, lang: v.lang,"
            + " localService: v.local, default: false, voiceURI: v.name })); } catch (e) { /* not ready yet */ }\n"
            + "})();";

    private final WebView web;
    private final TextToSpeech tts;
    private volatile boolean ready;
    private volatile String voicesJson = "[]";

    Speech(Context ctx, WebView web) {
        this.web = web;
        this.tts = new TextToSpeech(ctx.getApplicationContext(), status -> {
            if (status != TextToSpeech.SUCCESS) return;
            ready = true;
            voicesJson = listVoices();
            pushVoices();
        });
        tts.setOnUtteranceProgressListener(this);
    }

    /** Web-style tag for a voice: yue → zh-HK; Mandarin by script/region. */
    private static String webLang(Locale l) {
        String lang = l.getLanguage(), country = l.getCountry(), script = l.getScript();
        if ("yue".equals(lang)) return "zh-HK";
        if ("zh".equals(lang) || "cmn".equals(lang)) {
            if ("HK".equals(country) || "MO".equals(country)) return "zh-HK";
            if ("TW".equals(country) || "Hant".equals(script)) return "zh-TW";
            return "zh-CN";
        }
        return country.isEmpty() ? lang : lang + "-" + country;
    }

    private String listVoices() {
        JSONArray out = new JSONArray();
        try {
            Set<Voice> vs = tts.getVoices();
            if (vs != null) {
                for (Voice v : vs) {
                    Set<String> f = v.getFeatures();
                    if (f != null && f.contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) continue;
                    out.put(new JSONObject().put("name", v.getName())
                            .put("lang", webLang(v.getLocale()))
                            .put("local", !v.isNetworkConnectionRequired()));
                }
            }
        } catch (Exception ignored) {
            // an engine that can't list voices: none offered
        }
        return out.toString();
    }

    /** Tell the page which voices exist (after the engine starts, and on each page load). */
    void pushVoices() {
        if (!ready) return;
        String js = "window.__ttsVoices && window.__ttsVoices(" + voicesJson + ")";
        web.post(() -> web.evaluateJavascript(js, null));
    }

    @JavascriptInterface
    public String voices() {
        return voicesJson;
    }

    @JavascriptInterface
    public void speak(String id, String text, String lang, String voiceName, double rate) {
        if (!ready) { event(id, "error"); return; }
        Voice chosen = null;
        try {
            Set<Voice> vs = tts.getVoices();
            if (vs != null) for (Voice v : vs) if (v.getName().equals(voiceName)) { chosen = v; break; }
        } catch (Exception ignored) {
            // fall back to the language below
        }
        if (chosen != null) tts.setVoice(chosen);
        else if (!lang.isEmpty()) tts.setLanguage(Locale.forLanguageTag(lang));
        tts.setSpeechRate((float) rate);
        Bundle params = new Bundle();
        if (tts.speak(text, TextToSpeech.QUEUE_FLUSH, params, id) != TextToSpeech.SUCCESS) event(id, "error");
    }

    @JavascriptInterface
    public void stop() {
        if (ready) tts.stop();
    }

    void shutdown() {
        tts.shutdown();
    }

    private void event(String id, String kind) {
        String js = "window.__ttsEvent && window.__ttsEvent(" + JSONObject.quote(id) + "," + JSONObject.quote(kind) + ")";
        web.post(() -> web.evaluateJavascript(js, null));
    }

    @Override public void onStart(String id) { event(id, "start"); }
    @Override public void onDone(String id) { event(id, "end"); }
    @Override @Deprecated public void onError(String id) { event(id, "error"); }
    @Override public void onError(String id, int code) { event(id, "error"); }
    @Override public void onStop(String id, boolean interrupted) { event(id, "end"); }
}
