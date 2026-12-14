$elf = Join-Path $PSScriptRoot "build\pneumaos.elf"
if (-not (Test-Path $elf)) {
    Write-Host "Missing $elf. Run build.ps1 first." -ForegroundColor Red
    exit 1
}

if (-not (Get-Command qemu-system-x86_64 -ErrorAction SilentlyContinue)) {
    Write-Host "MISSING: qemu-system-x86_64" -ForegroundColor Red
    exit 1
}

qemu-system-x86_64 -kernel $elf -m 128M -display gtk
