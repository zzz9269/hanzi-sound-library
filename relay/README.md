# Relay for the Translate page

The Translate page can offer Taiwanese Hokkien, but no translator that has it can
be called from a web page. `worker.js` is a small server that stands in between.
It runs on Cloudflare Workers, whose free plan allows 100,000 requests a day, and
stores nothing.

It also improves the other translations. The page sends the text with its machine
translation, and a language model on Cloudflare's own
[Workers AI](https://developers.cloudflare.com/workers-ai/) puts it the way people
say it. Cloudflare
[keeps none of the text](https://developers.cloudflare.com/workers-ai/platform/data-usage/).
What Lohankha translates is never changed.

| Into | Model | Neurons a sentence |
|---|---|---|
| Cantonese, Mandarin, Japanese, Korean, Vietnamese | `gemma-4-26b-a4b-it`, thinking off | about 3 |
| Mandarin, from Cantonese | `gpt-oss-120b` | about 12 |

The free plan gives 10,000 neurons a day: about 600 short sentences into every
language at once, or some 3,000 into one of them. When they run out the calls
fail and cost nothing, and the page shows the machine translation as it is.

Compared on 28 December 2026:

- **Who did what, and whose it is** ("Can I stay at your house?"): `gpt-oss-120b`
  lost the meaning of some in Japanese and Korean, and thinking longer mended the
  Japanese but took 7 seconds (at most 22). Gemma 4 with a few worked examples in
  its instructions got them right in half a second. Without the examples it too
  made my home of yours.
- **Set phrases** ("Can I get the bill please?"): told to change the draft as
  little as possible, `gpt-oss-120b` left Cantonese as 可唔可以俾張單呀. Gemma 4, told to
  say what people say at that moment, has 唔該，埋單呀.

Test any change to the instructions on both kinds, in all five languages.

**It is switched on**, with Lohankha, at `https://relay.hanzi-sound.workers.dev/`
(since 27 December 2026). To switch it off, empty `RELAY.url` in
`web/js/translate.js`: the page then stops offering Taiwanese and
shows the machine translations as they are. A change to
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
5. **Settings** → **Bindings** → **Add binding** → **Workers AI**, named `AI`. Without it translations stay as they come.
6. Copy the Worker's `workers.dev` address into `RELAY.url`. For EzTranslate also set `by`, `site`, and `langs: ["zh"]`, so that other languages go by way of Mandarin; it can't translate *from* Taiwanese.

The relay answers only pages in `ORIGINS` (this app), takes at most 500 characters
at a time and 20 requests a minute from one visitor. Tests: `tests/test_translate.py`.
