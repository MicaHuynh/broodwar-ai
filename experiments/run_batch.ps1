# Runs every match listed under "runs" in one or more experiment files, one at a time.
#
#   powershell -File experiments\run_batch.ps1 -StarCraftDir <folder> -Experiments e0,e0-single
#
# Needs: Chaoslauncher open (not elevated) with BWAPI enabled, the test maps in
# <StarCraft>\Maps\MicaptLab (tools/lab_map), and no game or bot running.
# bwapi.ini is changed while the batch runs and restored at the end.
param(
    [Parameter(Mandatory)][string]$StarCraftDir,
    [string[]]$Experiments = @('e0', 'e0-single'),
    [int]$TimeoutSeconds = 180
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$ini = Join-Path $StarCraftDir 'bwapi-data\bwapi.ini'
$exe = Join-Path $repo 'src\MicaptBot\bin\Debug\net10.0\MicaptBot.exe'
$raw = Join-Path $repo 'data\raw'

Add-Type @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class Launcher
{
    private delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] private static extern bool EnumWindows(EnumProc proc, IntPtr lParam);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr parent, EnumProc proc, IntPtr lParam);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] private static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int max);
    [DllImport("user32.dll")] private static extern bool PostMessage(IntPtr hWnd, uint msg, IntPtr w, IntPtr l);

    // Presses the Start button of Chaoslauncher and returns how many were found.
    public static int PressStart(uint processId)
    {
        var buttons = new List<IntPtr>();
        EnumWindows((top, a) =>
        {
            uint owner;
            GetWindowThreadProcessId(top, out owner);
            if (owner != processId) return true;
            EnumChildWindows(top, (child, b) =>
            {
                var text = new StringBuilder(64);
                GetWindowText(child, text, 64);
                if (text.ToString().Replace("&", "") == "Start") buttons.Add(child);
                return true;
            }, IntPtr.Zero);
            return true;
        }, IntPtr.Zero);

        if (buttons.Count == 1) PostMessage(buttons[0], 0x00F5, IntPtr.Zero, IntPtr.Zero); // BM_CLICK
        return buttons.Count;
    }
}
'@

function Set-Key($text, $key, $value) { $text -replace "(?m)^;?$key\s*=.*?(?=\r?`$)", "$key = $value" }

function Get-RunFolders { @(Get-ChildItem $raw -Directory -ErrorAction SilentlyContinue | ForEach-Object Name) }

if (Get-Process StarCraft, MicaptBot -ErrorAction SilentlyContinue) { throw 'A game or bot is already running' }
$launcherId = (Get-Process Chaoslauncher).Id
if (-not (Test-Path $exe)) { throw 'Build the bot first: dotnet build' }

# "powershell -File" passes "e0,e0-single" as one string, so split it here.
$jobs = foreach ($name in ($Experiments -split ',')) {
    $json = (Get-Content (Join-Path $PSScriptRoot "$name.json") -Raw) -replace '(?m)^\s*//.*$', ''
    $config = $json | ConvertFrom-Json
    foreach ($start in $config.runs.PSObject.Properties) {
        for ($i = 1; $i -le $start.Value; $i++) {
            [pscustomobject]@{ Name = $name; Map = $config.map.Replace('*', $start.Name) }
        }
    }
}

$original = [IO.File]::ReadAllText($ini)
$failed = 0
try {
    $number = 0
    foreach ($job in $jobs) {
        $number++
        $text = Set-Key $original 'map' "maps/MicaptLab/$($job.Map)"
        $text = Set-Key $text 'game_type' 'USE_MAP_SETTINGS'
        $text = Set-Key $text 'enemy_count' 1
        [IO.File]::WriteAllText($ini, $text)

        $before = Get-RunFolders
        $bot = Start-Process $exe -ArgumentList "--experiment $($job.Name)" -WorkingDirectory $repo -WindowStyle Hidden -PassThru
        Start-Sleep -Seconds 3
        $buttons = [Launcher]::PressStart($launcherId)
        if ($buttons -ne 1) { Stop-Process -Id $bot.Id -Force; throw "Expected one Start button, found $buttons" }

        # The bot exits by itself after writing runs.csv.
        $exited = $bot.WaitForExit($TimeoutSeconds * 1000)
        if (-not $exited) { Stop-Process -Id $bot.Id -Force -ErrorAction SilentlyContinue }
        Stop-Process -Name StarCraft -Force -ErrorAction SilentlyContinue

        $folder = Get-RunFolders | Where-Object { $before -notcontains $_ } | Select-Object -Last 1
        $finished = $folder -and (Test-Path (Join-Path $raw "$folder\runs.csv"))
        if (-not $finished) { $failed++ }
        "$number/$($jobs.Count) $($job.Name) $($job.Map) run=$folder finished=$([bool]$finished)"
        Start-Sleep -Seconds 4
    }
}
finally {
    [IO.File]::WriteAllText($ini, $original)
    "bwapi.ini restored; $failed run(s) did not finish"
}
