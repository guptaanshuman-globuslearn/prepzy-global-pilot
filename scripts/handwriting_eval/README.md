# Handwriting reading evaluation (docs/55 section 7)

Synthetic handwriting-style pages of SAT working, made with open handwriting fonts (SIL OFL, from
github.com/google/fonts) plus phone-photo effects. **Not real handwriting**: use it to compare readers and
catch regressions, then confirm on a consented real corpus before changing thresholds.

```
# fonts: put .ttf files from google/fonts (ofl/caveat, patrickhand, indieflower, kalam, shadowsintolight,
# gloriahallelujah, reeniebeanie, architectsdaughter) in ./fonts, or set HW_FONTS
python make_corpus.py /tmp/hw/clean            # 76 pages, ground truth in manifest.json
HARD=1 python make_corpus.py /tmp/hw/hard      # stronger blur, noise, perspective, 1100 px, JPEG 45-65
# keys come from the environment only (OPENAI_API_KEY, PREPZY_MATHPIX_APP_ID, PREPZY_MATHPIX_APP_KEY)
python -I read_all.py /tmp/hw/hard             # one call per page per reader, cached in hard/cache
python score.py /tmp/hw/hard                   # reading accuracy and silent alterations per strategy
python replay.py /tmp/hw/hard                  # the app's real pipeline (ConsensusReader) on the cached replies
python e2e.py /tmp/hw/hard                     # verdict and first-wrong-line accuracy through the checker
```
