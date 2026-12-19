# Viral audio sources & licensing

| Source | Route | Licence rule |
|---|---|---|
| Original synth (`generate_synth_assets.py`) | generated in-repo, 56 assets | CC0, commercial, no attribution |
| Freesound https://freesound.org/docs/api/ | official API only, `audio/select_audio.freesound_discover` | CC0 / CC-BY only; NC/ND/SA/unclear rejected; attribution + source URL stored in manifest; key = GitHub secret `FREESOUND_API_KEY` (env only, never logged); absent/down = graceful empty |
| Mixkit https://mixkit.co/free-sound-effects/ | **manual** curation/download by a human, then add manifest entry with exact licence + date | no scraping / bulk download scripts |
| Meta Sound Collection https://www.facebook.com/sound/collection/ | **manual** curation for Instagram/Facebook only | do not assume licence covers other platforms; no automated scraping |

Every manifest asset: source URL, creator, exact licence,
commercial-use eligibility, attribution requirement, download date.
`python audio/validate_audio.py` rejects unknown/incompatible licences.

## MP4s in git trade-off
Publish uses raw.githubusercontent.com URL of `published-viral/<date>-<slot>/reel.mp4`,
so that one MP4 per slot must be committed for Meta to fetch it.
Removing MP4s from history needs external public hosting (e.g. release
assets / object storage) + publisher URL change — not done here to avoid
breaking publishing. Interim: only final reel.mp4 committed; scenes/beds/
voice intermediates are not added by the workflow commit step.
