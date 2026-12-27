// The relay between the Translate page and a Taiwanese Hokkien translator.
//
// No translator with Taiwanese can be called from a web page: one needs a
// secret key, the other a token from its own site. This small Cloudflare Worker
// stands in between. It keeps nothing: no text, no addresses, no logs.
// Setting it up: relay/README.md.
//
//   POST { "q": "今天天氣很好。", "from": "zh", "to": "nan" }
//     → { "text": "今仔日天氣真好。", "tailo": "Kin-á-ji̍t thinn-khì tsin hó." }

// Settings (Worker → Settings → Variables):
//   ENGINE   "lohankha" or "eztranslate"; without it every request is refused
//   EZ_KEY   the EzTranslate API key, as a *secret*
//   ORIGINS  pages allowed to ask, separated by spaces
const ORIGINS = "https://zzz9269.github.io";
const MAX_CHARS = 500;
const PER_MINUTE = 20;                  // for each visitor

class Refused extends Error { constructor(status, why) { super(why); this.status = status; } }

const ENGINES = {
  // Lohankha, https://translate.lohankha.tw. Its terms (§4) allow passing its
  // translations on only with written permission. Its team gave this app that in
  // December 2026, for use as built here: through a relay that stores nothing,
  // with credit and a link on the page. Another app needs its own.
  lohankha: {
    langs: { zh: "zh-tw", "zh-cn": "zh-cn", en: "en", ja: "ja", ko: "ko", nan: "tai" },
    async run(q, from, to) {
      const site = "https://translate.lohankha.tw", page = `${site}/en/`;
      const token = async () => {
        const r = await fetch(page, { headers: { "User-Agent": UA } });
        const t = /csrftoken=([^;]+)/.exec(r.headers.get("Set-Cookie") || "")?.[1];
        await r.body?.cancel();
        if (!t) throw new Refused(502, "no token");
        return t;
      };
      const ask = (t) => fetch(`${site}/api/translate/`, {
        method: "POST",
        headers: { "User-Agent": UA, "X-CSRFToken": t, Cookie: `csrftoken=${t}`, Referer: page, Origin: site },
        body: new URLSearchParams({ key: q, input_lang: this.langs[from], output_format: to === "nan" ? "tai-han" : this.langs[to], lmj: "tailo", ip: "" }),
      });
      let r = await ask(lohankhaToken ||= await token());
      if (r.status === 403) r = await ask(lohankhaToken = await token());     // the token ran out
      if (!r.ok) throw new Refused(r.status === 429 ? 429 : 502, `translator ${r.status}`);
      const { output = "", lmj = "" } = (await r.json()).result || {};
      return { text: output, tailo: to === "nan" ? lmj : "" };
    },
  },
  // EzTranslate, https://eztranslate.com.tw/docs/hokkien-translation: paid,
  // Mandarin into Taiwanese only. A job is sent, then asked after until done.
  eztranslate: {
    langs: { zh: 1, "zh-cn": 1, nan: 1 },
    async run(q, from, to, env) {
      if (to !== "nan") throw new Refused(400, "only into nan");
      const site = "https://eztranslate.com.tw", auth = { Authorization: `Bearer ${env.EZ_KEY}` };
      const read = async (r) => {
        if (r.status === 429) throw new Refused(429, "busy");
        if (!r.ok) throw new Refused(502, `translator ${r.status}`);
        return r.json();
      };
      let r = await fetch(`${site}/api/v1/hokkien/translations`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ text: q, audio: false }),
      });
      let job = await read(r);
      for (let n = 0; n < 15 && /^(queued|processing)$/.test(job.status); n++) {
        await new Promise((ok) => setTimeout(ok, 1000 * Math.min(Math.max(+r.headers.get("Retry-After") || 1, 1), 5)));
        r = await fetch(`${site}/api/v1/hokkien/translations/${encodeURIComponent(job.id)}`, { headers: auth });
        job = await read(r);
      }
      if (job.status !== "completed") throw new Refused(502, `job ${job.status}`);
      return { text: job.result?.hanji || "", tailo: job.result?.tailo || "" };
    },
  },
};
const UA = "generic-client/1.0";
let lohankhaToken = "";

// Asks in the last minute, by visitor. Kept in memory only, so it's a brake and
// not a wall: Cloudflare runs several copies and restarts them.
let asked = new Map(), since = 0;
function brake(who, now = Date.now()) {
  if (now - since > 60000) { asked = new Map(); since = now; }
  const n = (asked.get(who) || 0) + 1;
  asked.set(who, n);
  if (n > PER_MINUTE) throw new Refused(429, "too many");
}

export default {
  async fetch(req, env = {}) {
    const origin = req.headers.get("Origin") || "", mine = (env.ORIGINS || ORIGINS).split(/\s+/).includes(origin);
    const headers = { "Cache-Control": "no-store", Vary: "Origin", ...(mine && {
      "Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400" }) };
    const reply = (status, body) => Response.json(body, { status, headers });
    if (req.method === "OPTIONS") return new Response(null, { status: mine ? 204 : 403, headers });
    try {
      if (!mine) throw new Refused(403, "not from here");
      if (req.method !== "POST") throw new Refused(405, "POST only");
      const engine = Object.hasOwn(ENGINES, env.ENGINE || "") && ENGINES[env.ENGINE];
      if (!engine) throw new Refused(503, "no translator chosen");
      const { q, from, to } = await req.json().catch(() => ({}));
      const text = typeof q === "string" ? q.trim() : "";
      if (!text || Array.from(text).length > MAX_CHARS) throw new Refused(400, `1 to ${MAX_CHARS} characters`);
      if (from === to || !Object.hasOwn(engine.langs, from) || !Object.hasOwn(engine.langs, to) || (from !== "nan" && to !== "nan")) throw new Refused(400, "language");
      brake(req.headers.get("CF-Connecting-IP") || "");
      const out = await engine.run(text, from, to, env);
      if (!out.text.trim()) throw new Refused(502, "empty");
      return reply(200, { text: out.text.trim(), tailo: out.tailo.trim() });
    } catch (err) {
      // never the engine's own words: they could hold the key or the text
      return reply(err instanceof Refused ? err.status : 502, { error: err instanceof Refused ? err.message : "failed" });
    }
  },
};
