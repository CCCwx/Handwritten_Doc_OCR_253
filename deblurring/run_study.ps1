param(
    [string]$OutputDirectory = "outputs/deblur-study",
    [string]$CaptureDirectory = "data/deblur_capture_pilot"
)

$ErrorActionPreference = "Stop"
$studyWorkspace = Split-Path -Parent $PSScriptRoot
$studyPython = Join-Path $studyWorkspace ".venv/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $studyPython -PathType Leaf)) {
    throw "Install the project environment described in deblurring/STUDY.md first."
}

function Invoke-StudyStep {
    param([string[]]$Arguments)
    & $studyPython @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Study step failed with exit code $LASTEXITCODE. Existing results are preserved."
    }
}

Push-Location $studyWorkspace
try {
    Invoke-StudyStep -Arguments @("-m", "deblurring.preparation", "--root", $CaptureDirectory, "--output", "$OutputDirectory/prepared")
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "samples", "--output", $OutputDirectory)
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "tune", "--output", $OutputDirectory)
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "restore", "--output", $OutputDirectory, "--split", "tuning")
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "evaluate", "--output", $OutputDirectory, "--split", "tuning")
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "select", "--output", $OutputDirectory)
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "restore", "--output", $OutputDirectory, "--split", "test")
    Invoke-StudyStep -Arguments @("-m", "deblurring.study", "evaluate", "--output", $OutputDirectory, "--split", "test")
    Invoke-StudyStep -Arguments @("-m", "deblurring.report", "--root", $OutputDirectory)
} finally {
    Pop-Location
}
