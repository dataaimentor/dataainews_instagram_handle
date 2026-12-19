# Conflict-proof state commits

Root cause 2026-12-19: evening reel run 50456986673 published
https://www.instagram.com/reel/DhHwBQdNI1T/ but bundle + publish-state
push died on a `state/history.json` rebase conflict (concurrent runs
append to the same JSON). Fix: every commit step uses
`scripts/commit_and_push.sh`, which rebases and union-merges
`state/*.json` via `scripts/merge_state.py`
(history lists union, publish_state dict union newest-wins,
audio_history/sources_dm deep union), keeps this run's generated
files for non-state conflicts, retries push 5x, and never leaves
unmerged files (clean abort + loud error instead).

## Workflow YAML: replace each commit step run block with one line
(generate-reels, generate-viral, sources-dm-poller, publish-state steps;
carousel workflow untouched per owner instruction)

    - name: Commit evening reel bundle and history
      if: always()
      run: bash scripts/commit_and_push.sh "chore: publish evening reel bundle [skip ci]" published-reels/ state/history.json state/audio_history.json

    - name: Commit publish state
      if: always()
      run: bash scripts/commit_and_push.sh "Publish reel: record publish state" state/publish_state.json

    - name: Commit package + history   # viral
      run: bash scripts/commit_and_push.sh "Data AI News viral package" published-viral state/history.json state/audio_history.json

    - name: Commit SOURCES DM state
      if: always()
      run: bash scripts/commit_and_push.sh "chore: record SOURCES DM state [skip ci]" state/sources_dm_state.json
