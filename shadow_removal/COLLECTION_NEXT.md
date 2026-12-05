# Phone extension capture record

Four new ink pages in `data/shadow_capture_extension/` expanded the experiment to two writers and two phone groups. The collection retains 20 original JPEGs including retakes. Fourteen photographs entered the principal analysis. The actual line counts are 10, 11, 8 and 8 for p06 through p09. Exact accepted paths, transcripts and reviewed line boxes are stored in the capture manifest.

| Name | Intended capture |
|---|---|
| `clear.jpg` | Entire page, evenly lit, in focus |
| `shadow_soft.jpg` | Soft edge across the writing and roughly half the sheet |
| `shadow_hard.jpg` | Distinct diagonal shadow edge crossing several lines |
| `shadow_hard_dark.jpg` | Similar coverage and a deeper hard shadow with legible strokes |

Preserve the same physical sheet, framing and focus across its photographs. Record actual spelling and line breaks, the writer, device and any known exposure changes. The filenames identify conditions and do not imply that all other physical factors were controlled.

p06/p07 supplied the tuning captures. Their two deep hard shadows had unconfirmed origins and were excluded. p08/p09 supplied the held-out photographs. New unsuffixed hard and deep-hard photos superseded the earlier versions. See the [protocol](EXTENSION_STUDY.md) and [results](EXTENSION_RESULTS.md).

```shell
python -m shadow_removal inspect --root data/shadow_capture_extension --output outputs/shadow-extension-audit.json
```
