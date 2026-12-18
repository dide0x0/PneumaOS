$ErrorActionPreference = "Stop"
$dir = $PSScriptRoot
$root = (Resolve-Path (Join-Path $dir "..\..")).Path
$nafs = Join-Path $root "NafsLogos"
$out = Join-Path $dir "build"
New-Item -ItemType Directory -Force -Path $out | Out-Null

foreach ($tool in @("python", "nasm", "gcc", "ld")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "MISSING: $tool" -ForegroundColor Red
        exit 1
    }
}

Push-Location $nafs
try {
    python -m compiler build-c (Join-Path $dir "boot.nafs") -o (Join-Path $out "boot_c.c")
    if ($LASTEXITCODE -ne 0) { throw "nafs build-c failed" }
}
finally {
    Pop-Location
}

Push-Location $dir
try {
    nasm -f elf32 boot.asm -o "$out\boot.o"
    if ($LASTEXITCODE -ne 0) { throw "nasm failed" }

    gcc -m32 -ffreestanding -nostdlib -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -Wall -Wno-unused-function -c "$out\boot_c.c" -o "$out\boot_c.o"
    if ($LASTEXITCODE -ne 0) { throw "gcc failed on boot_c.c" }

    gcc -m32 -ffreestanding -nostdlib -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -Wall -Wno-unused-function -c vga.c -o "$out\vga.o"
    if ($LASTEXITCODE -ne 0) { throw "gcc failed on vga.c" }

    gcc -m32 -ffreestanding -nostdlib -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -Wall -Wno-unused-function -c shim.c -o "$out\shim.o"
    if ($LASTEXITCODE -ne 0) { throw "gcc failed on shim.c" }

    ld -m elf_i386 -T linker.ld -o "$out\pneumaos.elf" "$out\boot.o" "$out\boot_c.o" "$out\vga.o" "$out\shim.o"
    if ($LASTEXITCODE -ne 0) { throw "ld failed" }

    Write-Host "Built: $out\pneumaos.elf" -ForegroundColor Green
}
finally {
    Pop-Location
}
