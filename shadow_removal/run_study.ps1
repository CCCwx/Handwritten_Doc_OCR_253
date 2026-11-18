param(
    [string]$OutputDirectory = "outputs/shadow-study",
    [string]$CaptureDirectory = "data/shadow_capture_pilot",
    [ValidateSet("synthetic_psnr", "real_cer")]
    [string]$TuningObjective = "synthetic_psnr",
    [switch]$AllTestAblations,
    [string]$ReviewMetadataDirectory = ""
)

$ErrorActionPreference = "Stop"
$studyWorkspace = Split-Path -Parent $PSScriptRoot
$studyPython = Join-Path $studyWorkspace ".venv/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $studyPython -PathType Leaf)) {
    throw "Prepare the project environment described in shadow_removal/STUDY.md first."
}

function Invoke-ShadowStep {
    param([string[]]$Arguments)
    & $studyPython @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Shadow study failed with exit code $LASTEXITCODE. Existing results are preserved."
    }
}

Push-Location $studyWorkspace
try {
    if (Test-Path -LiteralPath $OutputDirectory) {
        throw "Choose a new output directory. Existing experiments are preserved."
    }
    New-Item -ItemType Directory -Path "$OutputDirectory/audit" | Out-Null
    Copy-Item -LiteralPath "$CaptureDirectory/collection.json" -Destination "$OutputDirectory/audit/collection-reviewed.json"
    if ($ReviewMetadataDirectory) {
        Copy-Item -LiteralPath "$ReviewMetadataDirectory/protocol-before-evaluation.json" -Destination "$OutputDirectory/audit/protocol-before-evaluation.json"
        $studyContextScript = @'
import json, sys
from pathlib import Path
value = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
value['manifest_path'] = 'synthetic/records.json'
Path(sys.argv[2]).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
'@
        $studyContextScript | & $studyPython - "$ReviewMetadataDirectory/report-context.json" "$OutputDirectory/audit/report-context.json"
        if ($LASTEXITCODE -ne 0) { throw "Could not copy reviewed report metadata." }
    }
    Invoke-ShadowStep -Arguments @("-m", "shadow_removal", "inspect", "--root", $CaptureDirectory, "--output", "$OutputDirectory/audit/capture-audit.json")
    # The current pilot collection contains visually reviewed line boxes at width 1280.
    Invoke-ShadowStep -Arguments @("-m", "shadow_removal", "prepare", "--root", $CaptureDirectory, "--output", "$OutputDirectory/prepared")
    Invoke-ShadowStep -Arguments @("-m", "shadow_removal", "synthesize", "--manifest", "$OutputDirectory/prepared/records.json", "--output", "$OutputDirectory/synthetic")
    Invoke-ShadowStep -Arguments @("-m", "shadow_removal", "tune", "--manifest", "$OutputDirectory/synthetic/records.json", "--output", "$OutputDirectory/tuning-final", "--objective", $TuningObjective)
    $studyMethods = @("none", "fixed", "adaptive_only", "adaptive_mask", "no_adaptive_window", "no_mask", "no_color", "gamma_095", "stroke_aware", "docres")
    Invoke-ShadowStep -Arguments (@("-m", "shadow_removal", "benchmark", "--manifest", "$OutputDirectory/synthetic/records.json", "--frozen", "$OutputDirectory/tuning-final/frozen.json", "--split", "tuning", "--output", "$OutputDirectory/eval-tuning", "--ocr", "--max-side", "1024", "--methods") + $studyMethods)
    $studyTestArguments = @("-m", "shadow_removal", "benchmark", "--manifest", "$OutputDirectory/synthetic/records.json", "--frozen", "$OutputDirectory/tuning-final/frozen.json", "--split", "test", "--output", "$OutputDirectory/eval-test", "--ocr", "--max-side", "1024")
    if ($AllTestAblations) { $studyTestArguments += @("--methods") + $studyMethods }
    Invoke-ShadowStep -Arguments $studyTestArguments
    Invoke-ShadowStep -Arguments @("-m", "shadow_removal.pilot_report", "--root", $OutputDirectory)
} finally {
    Pop-Location
}
