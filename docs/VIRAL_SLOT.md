# VIRAL BREAKING slot — 13:00 + 21:00 IST

One funny/creepy/curious tech story per slot, BREAKING/TRENDING
huge headline + red highlight, rebuilt with original CSS visuals
(never another account's media), credited, AI interpretation
labelled, burned captions, SOURCES comment-to-DM.

Audio alternates (src/viral_audio.py): funny/creepy visual story ->
music-only original synth bed (drums/funny/tense, generated in code,
never copyrighted/trending audio) + big captions; complex story ->
voiceover with the bed ducked underneath. Borderline stories
alternate by date+slot. Caption credits "Original synth audio".

- Generate: `python scripts/generate_viral_reel.py --slot viral-13`
  (or `viral-21`) → `published-viral/<date>-<slot>/`
- Publish: `python scripts/publish_instagram.py --kind reel
  --slot viral-13 --no-dry-run` (guard key `<date>:reel:viral-13`,
  distinct from evening `<date>:reel` and `viral-21`)
- Scout feeds: `config/sources.yaml` + `config/viral_sources.yaml`

## Workflow file for parent browser edit

Connector cannot push `.github/workflows/*`. Create
`.github/workflows/generate-viral.yml` via GitHub web UI with:

```yaml
name: Generate + publish viral breaking reel
on:
  schedule:
    - cron: "20 7 * * *"    # 12:50 IST -> publish ~13:00
    - cron: "20 15 * * *"   # 20:50 IST -> publish ~21:00
  workflow_dispatch:
    inputs:
      slot:
        type: choice
        options: [viral-13, viral-21]
        default: viral-13
      publish:
        type: boolean
        default: false
permissions:
  contents: write
concurrency:
  group: dataainews-publish
  cancel-in-progress: false
jobs:
  viral:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install deps
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg fonts-dejavu-core espeak-ng
          pip install -r requirements.txt
      - name: Resolve slot
        id: slot
        run: |
          if [ "${{ github.event_name }}" = "workflow_dispatch" ]; then
            echo "slot=${{ inputs.slot }}" >> "$GITHUB_OUTPUT"
          elif [ "${{ github.event.schedule }}" = "20 7 * * *" ]; then
            echo "slot=viral-13" >> "$GITHUB_OUTPUT"
          else
            echo "slot=viral-21" >> "$GITHUB_OUTPUT"
          fi
      - name: Generate viral package (fresh every trigger)
        run: python scripts/generate_viral_reel.py --slot "${{ steps.slot.outputs.slot }}" --force
      - name: Commit package + history
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add published-viral state/history.json
          if git diff --cached --quiet; then echo "no changes"; exit 0; fi
          git commit -m "Data AI News viral package ${{ steps.slot.outputs.slot }}"
          for i in 1 2 3; do git pull --rebase origin main && git push origin HEAD:main && break || sleep 5; done
      - name: Publish viral reel to Instagram
        if: github.event_name == 'schedule' || inputs.publish
        env:
          IG_USER_ID: ${{ secrets.IG_USER_ID }}
          IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
          AUTO_PUBLISH: ${{ vars.AUTO_PUBLISH }}
        run: |
          python scripts/publish_instagram.py --kind reel \
            --slot "${{ steps.slot.outputs.slot }}" \
            --date "$(TZ=Asia/Kolkata date +%F)" --no-dry-run
      - name: Commit publish state
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add state/publish_state.json
          if git diff --cached --quiet; then echo "no state change"; exit 0; fi
          git commit -m "Publish viral reel: record publish state"
          for i in 1 2 3; do git pull --rebase origin main && git push origin HEAD:main && break || sleep 5; done
```

Install step mirrors generate-reels.yml (Chromium comes from the
runner/requirements, same as the evening reel).
