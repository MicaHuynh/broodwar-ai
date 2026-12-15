# Builds mine_lab.exe outside the repo.
# Usage: build.ps1 -Compiler <path to clang++.exe> -OpenBw <openbw checkout> -Out <mine_lab.exe>
param(
    [Parameter(Mandatory)] [string] $Compiler,
    [Parameter(Mandatory)] [string] $OpenBw,
    [Parameter(Mandatory)] [string] $Out
)
& $Compiler -std=c++14 -O2 -static -w -include exception -I $OpenBw (Join-Path $PSScriptRoot 'mine_lab.cpp') -o $Out
exit $LASTEXITCODE
