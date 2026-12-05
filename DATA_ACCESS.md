# Data, models, and experimental records

The [final report](Final_Report.pdf), English module results, and compact tables can be opened directly by collaborators in this private repository. Photographs, large image outputs, and the TrOCR and DocRes checkpoints use Git LFS.

## Obtain selected assets

Install Git LFS before checking out large assets. For a code-first checkout on macOS or Linux:

```sh
git lfs install
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/CCCwx/Handwritten_Doc_OCR_253.git
cd Handwritten_Doc_OCR_253
git lfs pull --include="data/geometry_capture_pilot/**"
```

Replace the include pattern with the dataset or study output you need. To obtain all tracked LFS assets on an authorized account, run `git lfs pull` and then `git lfs fsck`. A ZIP download may contain pointers in place of the image or weight files.

## Match each dataset to its results

| Inputs | Contents | Results |
| --- | --- | --- |
| [Deblurring pilot](data/deblur_capture_pilot) | Three handwritten pages photographed under clear, defocused, and motion-blurred conditions | [Measurements and figures](deblurring/RESULTS.md) · [Archived run](outputs/deblur-study) |
| [Camera shadow pilot](data/shadow_capture_pilot) | Three pages from the camera study | [Camera results](shadow_removal/RESULTS.md) · [Archived run](outputs/shadow-study-20261114) |
| [Phone shadow extension](data/shadow_capture_extension) | Four pages from two writers, including the original and retaken versions | [Phone results and exclusions](shadow_removal/EXTENSION_RESULTS.md) · [Archived run](outputs/shadow-extension-study-20261115) |
| [Geometry pilot](data/geometry_capture_pilot) | Three writers, 22 captures including retakes, 11 selected full-page inputs and four separate challenge cases | [Capture notes](data/geometry_capture_pilot/START_HERE.txt) · [Geometry results](geometry_correction/RESULTS_V5.md) |
| Geometry pilot plus phone extension | Inputs reused for the six-branch experiments, with three additional derived images | [Six-branch records](geometry_correction/results/v10-margin-artifacts/records.json) · [Figures](geometry_correction/results/v10-margin-artifacts/figures) |

Use each study’s manifest for sample membership. Duplicate versions of a photograph and repeated captures of a page do not count as additional independent pages.

## Models and provenance

The [model manifest](weights/model_sources.json) lists fixed revisions, retrieval URLs, sizes, and SHA-256 checksums. The optional MBD checkpoint for DocRes geometry is approximately 713 MB and is retrieved separately. To populate the model cache from the pinned sources:

```sh
python -m deblurring.setup_models --sources weights/model_sources.json
```

The [DocRes source snapshot](external/docres-source.json) identifies upstream revision `d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560`. The snapshot retains its [original license](external/DocRes/LICENSE). Checksums verify the pinned community-mirror files. Equivalence to the original OneDrive release was not independently tested.

Saved run manifests, OCR predictions and verification records document the original executions. Some contain workstation-specific paths, original-language annotations or hashes of the original reporting code and documents. Use the module guides and relative repository paths on a new machine. For exact historical bytes referenced by an audit, use repository revision `8378a178ec2d8c03214580c64ddddfbeb3e42369`. The repository distributes the compact V10 records and figures. The full pixel-level V10 execution archive was retained separately.
