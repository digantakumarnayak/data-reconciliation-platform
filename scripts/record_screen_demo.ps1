<#
.SYNOPSIS
    Screen Recording Demonstration Runner for the Generic Data Reconciliation Platform.

.DESCRIPTION
    Sets up the terminal environment (UTF-8, window sizing, color formatting)
    and executes the automated timed project walkthrough demonstration.
    Ideal for recording with Windows Game Bar (Win+Alt+R), Snipping Tool (Win+Shift+R),
    OBS Studio, or PowerPoint Screen Recorder.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\record_screen_demo.ps1
#>

# Enable ANSI escape codes and UTF-8 output
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

Clear-Host
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "   GENERIC DATA RECONCILIATION PLATFORM - SCREEN RECORDING READY" -ForegroundColor Yellow
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host " Recording Tips:" -ForegroundColor Green
Write-Host "   1. Press [Win + Shift + R] or [Win + Alt + R] to begin screen recording." -ForegroundColor White
Write-Host "   2. Adjust your terminal font size (Ctrl + Plus) for optimal clarity." -ForegroundColor White
Write-Host "   3. When ready, press any key to start the automated walkthrough." -ForegroundColor White
Write-Host ""
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "Press any key to begin demonstration..." -ForegroundColor Magenta
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")

# Execute the python demonstration walkthrough
$pythonPath = ".\.venv\Scripts\python.exe"
if (-Not (Test-Path $pythonPath)) {
    $pythonPath = "python"
}

& $pythonPath .\scripts\demo_walkthrough.py
