# Eight-Minute Project Update

[English presentation PDF](Project_Update_8min_20261117.pdf)

[English speaker script and rehearsal schedule](speaker_notes.md)

This version replaces the earlier 20-page presentation. It follows the requested eight-slide structure for the two completed artifact studies, without appendices:

| Slide | Required content | Speaker | Time |
|---|---|---|---:|
| 1 | Project title, team name, team members | Charles Zhang | 0:20 |
| 2 | Objective, overall metrics and system block diagram | Charles Zhang | 1:05 |
| 3 | Blur, recognition issues and proposed methods | Qianli Ma | 1:15 |
| 4 | Shadow, recognition issues and proposed methods | Wuxi Chen | 1:15 |
| 5 | Existing datasets, collected data and future collection | Charles Zhang | 1:05 |
| 6 | Preliminary blur comparisons and limitations | Qianli Ma | 1:15 |
| 7 | Preliminary shadow comparisons and limitations | Wuxi Chen | 1:15 |
| 8 | Next steps, rehearsal and submission | Charles Zhang | 0:30 |
| Total | | | 8:00 |

Team name: **Modular Restoration**, derived from the proposal title. Members follow the proposal: Qianli Ma, Wuxi Chen, Charles Zhang. The user confirmed that no formal team name exists and authorized a name based on the proposal title.

The approximately 887-word English script leaves room for pauses and handoffs at about 120 words per minute. Actual delivery must be timed in rehearsal, within 7:45-8:15. All three members participate. The notes include full-session attendance, presentation-order preparation, and the midnight November 20, 2026 submission deadline. The files have not been uploaded to a submission service.

The PDF uses English charts, real handwriting crops and an editable block diagram. The editable presentation is in `source/Project_Update_8min_20261117.pptx`. Its two data charts include embedded workbook snapshots. `talk.json` stores the speaking schedule and scripts, and `evidence.json` retains exact saved experimental counts and source hashes. The source precision remains unchanged, while native chart workbooks store 12 significant digits for Excel compatibility.

The presentation reports the deblur pilot and both shadow studies, emphasizing the phone extension in the shadow results slide. Public HCCD/IAM evaluation remains planned. Geometry and the combined system remain future work. No new restoration, OCR or model-training run was needed. Original datasets, model snapshots and full outputs are now available in the private repository through Git LFS; see [DATA_ACCESS.md](../../DATA_ACCESS.md).

`build_deck.mjs` authors the native slides from this evidence. `export_pdf.py` creates the PDF and rehearsal notes from the checked renderings. The PDF contains high-resolution slide images and a search layer, so its appearance matches the reviewed slides. Use the native source to edit the content.
