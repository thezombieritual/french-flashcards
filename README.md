# Français

Spaced-repetition French for Paul: everyday family life now, CEFR B2 on the way to French nationality by marriage.

The site is a static app. It works on an iPhone and on a Mac, offline, with no account. Progress stays on the phone. When a free Supabase project is filled in, the same reviews sync between devices.

**Live site:** https://thezombieritual.github.io/french-flashcards/

## Study

Open the site in Safari. Tap the share button, then **Add to Home Screen**. The icon opens full screen, like an app, and works without a connection after the first load.

A session shows a picture and the French (nouns include *le, la, l', les*). Concrete nouns also show a real photo. Tap the card to flip it. The back has the English, an example, and **Hear it**, which plays a bundled MP3: French on French cards, Mandarin on Chinese cards. The current card's audio is preloaded, and the MP3s have the leading silence trimmed, so Hear it and Speak on flip start immediately. **Speak on flip** in Settings plays it automatically. If an MP3 cannot load, the phone's `fr-FR` or `zh-CN` voice is used.

**Photo test** sits on the French study screen. It keeps only cards that have a photo, shows the photo alone on the front, and asks you to say what it is in French. Flip to see the word with its article, the English, and the audio. The count beside the toggle is how many French noun cards have photos.

**Record**, **Stop**, and **Play back** sit under Hear it on French cards. The recording stays in the browser memory for that card only, so you can compare it with the native audio. Nothing is uploaded.

**Again**, **Hard**, **Good**, and **Easy** schedule the card. The label on each button is the next gap. **Again** brings the card back in the same session and counts a lapse. Ten new cards a day is the default; every card that is already due is included too. Change the daily number in Settings. It applies the next time you start Study.

The home screen shows how many cards are due, how many new cards are left today, and the streak (days in a row with at least one review; today still counts if you studied yesterday). **Tricky cards** lists the words you have missed, most often first, and can export them as JSON.

## On your computer

```bash
npm install
npm test
npm run dev
```

The dev site is http://localhost:5173/french-flashcards/ . The `/french-flashcards/` prefix is required so the built site matches GitHub Pages.

`npm run build` writes `dist/`. `npm run preview` serves that build.

## GitHub Pages

Pushes to `main` run `.github/workflows/pages.yml`. The workflow installs dependencies, runs the tests, builds the static site, and deploys it with GitHub Actions. No paid host, no analytics.

The repository owner has to turn Pages on once. If https://thezombieritual.github.io/french-flashcards/ is not loading:

1. Open https://github.com/thezombieritual/french-flashcards/settings/pages
2. Under **Build and deployment**, set **Source** to **GitHub Actions** (not “Deploy from a branch”).
3. If the Actions tab says workflows are disabled, open **Settings → Actions → General** and allow actions.
4. Open the **Actions** tab, choose **Deploy to GitHub Pages**, and run the workflow. A push to `main` also starts it.
5. If the deploy job waits for approval, open **Settings → Environments → github-pages** and allow it. Personal repositories usually do not ask.

When the workflow is green, the site is at https://thezombieritual.github.io/french-flashcards/

## Deck format

Decks are JSON files in `decks/`. `decks/index.json` lists the files to ship, in study order, plus decks that are planned and not written yet.

```json
{
  "id": "travel",
  "name": "Travel",
  "description": "Stations, tickets, and asking the way.",
  "level": "A2",
  "language": "fr",
  "cards": [
    {
      "id": "travel-gare",
      "topic": "stations",
      "french": "gare",
      "article": "la",
      "english": "train station",
      "example": "La gare est près d'ici.",
      "exampleEn": "The station is nearby.",
      "icon": "twemoji/1f686.svg",
      "note": "Optional. Shown in small type on the back."
    }
  ]
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable id for the whole app. Progress is stored under this id. Changing it resets that card. |
| `name`, `description`, `level` | yes | Shown on the home screen. |
| `language` | no | Informational. The app speaks French. |
| `cards[].id` | yes | Unique across every deck. |
| `topic` | yes | Short group name, shown on the card. |
| `french` | yes | The word or phrase, without the article. |
| `article` | yes | `le`, `la`, `l'`, `les`, `un`, `une`, or `null` for a phrase, verb, number, or greeting. |
| `english` | yes | The meaning. |
| `example`, `exampleEn` | yes | One short sentence and its English. |
| `icon` | yes | Path under `public/icons/`, for example `twemoji/1f686.svg` or `custom/table.svg`. |
| `photo` | no | Path under `public/`, for example `photos/food-pain.webp`. Used by Photo test. |
| `photoCredit` | no | Attribution for a CC photo. |
| `audio` | no | Path under `public/`, for example `audio/fr/food-pain.mp3`. |
| `audioExample` | no | MP3 of the example sentence. |
| `note` | no | A warning such as a feminine form. |

To add a deck:

1. Add `decks/your-deck.json`.
2. Put its filename in the `files` array of `decks/index.json`.
3. Add one SVG per new picture under `public/icons/` and commit it. Do not hotlink.
4. Push to `main`. Pages rebuilds the site.

Nouns that start with a vowel or a mute *h* use `l'`, not `le` or `la`. The tests check that, and that every icon file exists.

Decks ship in this order: Family life, then Food and meals, Home and household, Time, Travel and transport, Health, Work, and French civic life. New French cards wait behind the earlier decks and still share the 10-a-day French allowance. Chinese is a separate track, with its own 5 new cards a day, so it never uses a French slot. On the home screen, choose Français, 中文, or Both. The streak counts a day if you review either language. Card progress for both languages uses the same Supabase tables, keyed by card id. No extra SQL is required.

Chinese cards show the simplified character on the front, and the traditional form when it differs. The back has pinyin with tone marks, the English meaning, the stroke count, the radical, a memory hook, and a stroke-order link. Hear it and Speak on flip play a bundled Mandarin MP3 of the hanzi. Stroke-name cards speak the stroke's Chinese name. If an MP3 cannot load, the phone's `zh-CN` voice is used.

The later deck still named on the home screen is B2 vocabulary.

## Scheduling

The scheduler is SM-2 with four grades.

- **Good** on a new card is due tomorrow, then in 6 days, then after `interval × ease` (ease starts at 2.5).
- **Easy** jumps to 4 days.
- **Hard** on a new card comes back in 10 minutes. On a review card the interval grows by 1.2.
- **Again** resets the ladder, lowers ease (never below 1.3), adds a lapse, and shows the card again in the same session.

Review dates are local midnights, so a card due “in 1 day” is there the next morning. The streak is the run of days with at least one review, including today. If you have not studied today, yesterday’s streak still shows until the day is over.

## Supabase

Reviews are stored in IndexedDB (and mirrored to localStorage if IndexedDB is unavailable). This site is connected to the Supabase project in `src/config.ts`. The anon key there is public. Row-level security lets a signed-in person read and write only their own rows.

On the phone, open **Settings**, choose **Create account**, and use an email and a password of at least 8 characters. Sign in with that same password on each device. **Sync now** is there if you want to push immediately. Opening the app, and each grade after you are signed in, sync on their own.

In **Authentication → Providers → Email**, turn **Confirm email** off if the password should work immediately inside the installed iPhone app. After your account exists, turn off new sign-ups so nobody else can create one. The SQL for the tables is `supabase/migrations/001_init.sql` and has already been applied.

If the phone is offline, the review is saved locally and sent the next time you are online and signed in. If two devices reviewed the same card, the review with the later timestamp wins, and that whole schedule is kept. Review dates from both devices still count toward the streak.

## Privacy

There is no analytics and no third-party tracker. Pictures, photos, audio, fonts, and decks are part of the site. Microphone recordings stay in the browser and are discarded when you change card. The only network account is Supabase, and only after you fill in the config and sign in.

## Asset scripts

Photos and audio are fetched with free, openly licensed sources. No API keys.

```bash
python3 -m pip install pillow edge-tts
python3 scripts/fetch_photos.py
python3 scripts/fetch_audio.py
python3 scripts/fetch_audio_zh.py
python3 scripts/trim_audio.py
```

`scripts/fetch_photos.py` searches Wikimedia Commons for the concrete nouns listed in `scripts/photo_queries.json`, keeps JPEG/PNG/WebP files with an open license, and writes compressed WebP files to `public/photos/`. `scripts/fetch_audio.py` looks for Lingua Libre French recordings on Commons of the full spoken prompt, including the article on noun cards (`la maison`, `l'eau`). A bare headword recording is not used. When no exact match exists, the script falls back to `edge-tts` (`fr-FR-DeniseNeural`) and writes mono MP3s to `public/audio/fr/`. `scripts/fetch_audio_zh.py` does the same for the Chinese starter deck: a Lingua Libre Mandarin recording when the hanzi matches, otherwise `edge-tts` (`zh-CN-XiaoxiaoNeural`) in `public/audio/zh/`. Stroke-name cards speak the stroke's Chinese name. `scripts/trim_audio.py` removes leading silence from those MP3s without clipping the first sound.

## Credits

Emoji art is [Twemoji](https://github.com/jdecked/twemoji), © Twitter, Inc. and other contributors, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The files in `public/icons/twemoji/` are unmodified. The license text is beside them.

Noun photos are resized copies of Wikimedia Commons files. Human French pronunciations come from Lingua Libre recordings on Commons when the recording matches the full card text, including the article on noun cards. Mandarin pronunciations use Lingua Libre when the hanzi matches, otherwise neural speech. Attribution for each file is in `public/photos/ATTRIBUTION.txt`, `public/audio/fr/ATTRIBUTION.txt`, and `public/audio/zh/ATTRIBUTION.txt`.

Number, weekday, and a few household pictures (table, stairs, fridge, oven, sink, sugar, balcony) were drawn for this app and are in the public domain.

Fraunces and Source Sans 3 are used under the SIL Open Font License. The license texts are in `public/fonts/`.
