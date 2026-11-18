# Private research archive and Git LFS

The repository includes the collected datasets, experimental records, restoration outputs, frozen parameters, OCR predictions, model snapshots, reports and the DocRes source snapshot. Access follows the private repository's collaborator permissions.

## Download

Install Git LFS before cloning. A GitHub ZIP download may not include the actual LFS assets, so use a Git clone with Git LFS for the complete experiment archive.

```powershell
git lfs install
git clone https://github.com/CCCwx/Handwritten_Doc_OCR_253.git
cd Handwritten_Doc_OCR_253
git lfs pull
git lfs fsck
```

To start with code and download only selected artifacts:

```powershell
$env:GIT_LFS_SKIP_SMUDGE = '1'
git clone https://github.com/CCCwx/Handwritten_Doc_OCR_253.git
Remove-Item Env:GIT_LFS_SKIP_SMUDGE
cd Handwritten_Doc_OCR_253
git lfs pull --include='data/**,outputs/shadow-extension-study-20261115/**'
```

## Included records

| Path | Contents |
|---|---|
| `data/deblur_capture_pilot/` | Original photographs, reviewed text and collection metadata |
| `data/shadow_capture_pilot/` | The three-page camera shadow pilot |
| `data/shadow_capture_extension/` | Four new handwriting pages, all uploaded source versions and audit exclusions |
| `outputs/deblur-study/` | Prepared inputs, restoration outputs, frozen calibration, OCR predictions and complete reports |
| `outputs/shadow-study-20261114/` | Camera shadow pilot and diagnostics |
| `outputs/shadow-extension-study-20261115/` | Final phone extension, split-specific metrics and verification evidence |
| Other `outputs/` directories | Development, capture-audit, retake and model-verification records |
| `weights/` | Fixed TrOCR and DocRes weights, configurations and source/checksum records |
| `external/DocRes/` | Upstream source, examples and original MIT license; nested Git metadata is excluded |
| `reports/project_update_8min_20261117/` | The current eight-slide English PDF, editable PPTX, timing plan and speaker notes |

The archived exclusions and old capture versions remain available for provenance. They are not extra independent handwriting pages and do not automatically join a benchmark. Read the final manifests and study protocols before recomputing scores.

Audited files under `data/`, `outputs/`, `weights/` and the numerical report snapshots retain their original bytes. `.gitattributes` disables line-ending normalization for these records so that the saved SHA-256 checks remain meaningful after a clone. LFS assets also retain their exact bytes.

Some historical JSON files contain absolute paths from the original Windows workstation. Keeping these records unchanged preserves provenance; running on another machine may require rebuilding prepared manifests or resolving those paths relative to the new checkout. See the study instructions rather than editing frozen records in place.

## External source and models

DocRes source commit: `d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560`. The checked-in source is a snapshot, not a Git submodule. Its original license is retained at `external/DocRes/LICENSE`; local `.git` metadata is not uploaded.

Model origins, fixed revisions, URLs and SHA-256 checks remain in `weights/model_sources.json`. DocRes weights came from a community mirror and were not independently compared byte-for-byte against upstream OneDrive. Including the weights does not change that limitation. Model inference runs locally; versioning the research archive in this private repository is a separate, user-authorized action.

## Excluded local files

The virtual environment, Python/test caches, temporary browser profiles, scratch artifacts, superseded presentation backups, workstation configuration, credentials and nested `.git` directories remain local. They are not needed to review or reproduce the archived experiments. Recreate the Python environment from `pyproject.toml` and `requirements-lock-py313.txt`.

Large research assets use LFS and count toward the repository owner's LFS storage/download allowance. New contributors should avoid repeatedly downloading unnecessary model and output directories.
