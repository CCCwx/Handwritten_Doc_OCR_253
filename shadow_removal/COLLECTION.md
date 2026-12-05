# Camera capture protocol

The completed pilot used three ink pages, each with an earlier clear reference and three new shadow photographs. The participants confirmed the same physical pages and text were reused. A Sony α7C II and Tamron 28–200 mm lens were used for the new pictures. Pages p01 and p02 are tuning pages and p03 is held out. Only the first three pages enter the study. See [camera pilot results](RESULTS.md) and the [phone extension capture record](COLLECTION_NEXT.md).

In `data/shadow_capture_pilot/writer1-pXX/`, the files have these roles.

| Filename | Intended capture |
|---|---|
| `clear.jpg` | Sharp photograph of the full page under even light |
| `shadow_s1.jpg` | Light, soft shadow over about one-quarter to one-third of the page |
| `shadow_s2.jpg` | More distinct shadow crossing lines, covering roughly half the page |
| `shadow_s3.jpg` | Deeper or harder shadow over roughly one-half to two-thirds, with writing still legible |

Keep the sheet flat, center the text, and hold framing and focus steady. Position the object casting the shadow outside the frame. Preserve the original JPEG without filters or electronic brightening. The names identify intended conditions. Actual darkness, edge profile and coverage vary. Preserve the transcript of the actual handwriting and assign all variants of a physical page to one split.

```shell
python -m shadow_removal inspect --root data/shadow_capture_pilot --output outputs/shadow-capture-audit.json
```

The inspector checks required paths and readability. `ready_for_ocr` also requires verified transcripts. Review the raw photos, text area and line boxes visually before using a new collection.
