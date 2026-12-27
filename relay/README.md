# Relay for Taiwanese Hokkien and Cantonese

The Translate page can offer Taiwanese Hokkien, but no translator that has it can
be called from a web page. `worker.js` is a small server that stands in between.
It runs on Cloudflare Workers, whose free plan allows 100,000 requests a day, and
stores nothing.

It also improves Cantonese. The page sends the text with one or two machine
translations, and `gpt-oss-120b` on Cloudflare's own
[Workers AI](https://developers.cloudflare.com/workers-ai/) picks the one a local
would say, or fixes it. Cloudflare
[keeps none of the text](https://developers.cloudflare.com/workers-ai/platform/data-usage/).
The free plan gives 10,000 neurons a day, about 800 short sentences (75 took 907 on
27 December 2026). When they run out the calls fail and cost nothing, and the page shows the machine
translation as it is.

**It is switched on**, with Lohankha, at `https://relay.hanzi-sound.workers.dev/`
(since 27 December 2026). To switch it off, empty `RELAY.url` in
`web/js/translate.js`: the page then stops offering Taiwanese and
leaves Cantonese as translated. A change to
`worker.js` here reaches the relay only when it is pasted into the Worker again.

| `ENGINE` | Languages | Cost | Needs |
|---|---|---|---|
| `lohankha` | Taiwanese both ways with Mandarin, English, Japanese, Korean | free | written permission from Lohankha (their [terms](https://translate.lohankha.tw/en/tos/), §4). **This app has it** (December 2026), on the terms below; a copy of this project needs its own |
| `eztranslate` | Mandarin into Taiwanese only | 1 credit per translation of up to 500 characters ([prices](https://eztranslate.com.tw/pricing)) | an account and an API key |

Lohankha agreed to a free, non-profit app that sends text through a relay, stores
none of it, limits how often each visitor can ask, and credits Lohankha with a
link beside the translation. Ask them again before changing any of that.

## Switching it on

1. In the [Cloudflare dashboard](https://dash.cloudflare.com/), go to **Workers & Pages** → **Create application** and make a new Worker.
2. Replace its code with `worker.js` and deploy it.
3. **Settings** → **Variables and Secrets** → **Add**: `ENGINE`, with a value from the table. For EzTranslate also add `EZ_KEY`, type **Secret**. Never put the key in a file here: this repository is public.
4. **Settings** → **Observability**: turn the logs off. New Workers keep a log of requests, and this one is to store nothing.
5. **Settings** → **Bindings** → **Add binding** → **Workers AI**, named `AI`. Without it Cantonese stays as translated.
6. Copy the Worker's `workers.dev` address into `RELAY.url`. For EzTranslate also set `by`, `site`, and `langs: ["zh"]`, so that other languages go by way of Mandarin; it can't translate *from* Taiwanese.

The relay answers only pages in `ORIGINS` (this app), takes at most 500 characters
at a time and 20 requests a minute from one visitor. Tests: `tests/test_translate.py`.
