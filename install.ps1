<#
Harness Check installer for Windows (PowerShell 5.1 or newer).

  install-windows.bat                     install for your user (skills in ~\.claude, catalog in ~\.outcome-os)
  install-windows.bat -Check              check the installation
  install-windows.bat -Uninstall          remove it: your own edits stay, folders it replaced come back
  -Scope Project -Project <folder>        install into one project (<folder>\.claude, <folder>\.outcome-os, <folder>\CLAUDE.md)
  -ClaudeDir <folder>                     use another Claude folder (default: CLAUDE_CONFIG_DIR, else ~\.claude)
  -DataDir <folder>                       keep the catalog somewhere else (user scope; default ~\.outcome-os)

The catalog lives outside the .claude folder because Claude Code asks before it edits anything in .claude.
Before the first install it copies your CLAUDE.md and any skill folder with the same name into
<data folder>\backup\<date-time>\. Running it again gives the same result.
#>
[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$Check,
    [ValidateSet('User', 'Project')][string]$Scope = 'User',
    [string]$Project = '',
    [string]$ClaudeDir = '',
    [string]$DataDir = ''
)
$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Payload = Join-Path $Here 'os'
$StartMark = '<!-- outcome-os:start -->'
$EndMark = '<!-- outcome-os:end -->'
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$AllowedKeys = @('name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools')

function Read-Text([string]$Path) { return [System.IO.File]::ReadAllText($Path, $Utf8) }
function Write-Text([string]$Path, [string]$Text) { [System.IO.File]::WriteAllText($Path, $Text, $Utf8) }
function Get-Sha([string]$Path) { return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLower() }

$DefaultClaude = Join-Path $HOME '.claude'
if ($Scope -eq 'User') {
    if ($ClaudeDir) { $Base = $ClaudeDir } elseif ($env:CLAUDE_CONFIG_DIR) { $Base = $env:CLAUDE_CONFIG_DIR } else { $Base = $DefaultClaude }
    $Base = [System.IO.Path]::GetFullPath($Base)
    $Memory = Join-Path $Base 'CLAUDE.md'
    $DefaultData = [System.IO.Path]::GetFullPath((Join-Path $HOME '.outcome-os'))
    if ($DataDir) { $Data = [System.IO.Path]::GetFullPath($DataDir) } else { $Data = $DefaultData }
    if ($Data.TrimEnd('\') -ieq $DefaultData.TrimEnd('\')) {
        $Import = '@~/.outcome-os/catalog.md'
    } else {
        $Import = '@' + ((Join-Path $Data 'catalog.md') -replace '\\', '/')
    }
} else {
    if (-not $Project) { $Project = (Get-Location).Path }
    $Project = [System.IO.Path]::GetFullPath($Project)
    if (-not (Test-Path -LiteralPath $Project -PathType Container)) { throw "Project folder not found: $Project" }
    $Base = Join-Path $Project '.claude'
    $Memory = Join-Path $Project 'CLAUDE.md'
    $Data = Join-Path $Project '.outcome-os'
    $Import = '@.outcome-os/catalog.md'
}
$SkillsDir = Join-Path $Base 'skills'
$Manifest = Join-Path $Data 'manifest.txt'

function Read-Manifest {
    $m = @{}
    if (Test-Path -LiteralPath $Manifest) {
        foreach ($line in ((Read-Text $Manifest) -split "`n")) {
            $line = $line.TrimEnd("`r")
            $i = $line.IndexOf('=')
            if ($i -gt 0) { $m[$line.Substring(0, $i)] = $line.Substring($i + 1) }
        }
    }
    return $m
}

function Write-Manifest($m) {
    $lines = @()
    foreach ($k in @('version', 'scope', 'backup', 'memory_existed', 'skills', 'preexisting', 'catalog_sha')) {
        if ($m.ContainsKey($k)) { $lines += "$k=$($m[$k])" }
    }
    Write-Text $Manifest (($lines -join "`n") + "`n")
}

function Get-Block([string]$Nl) {
    $body = (Read-Text (Join-Path $Payload 'router.md')).Replace("`r`n", "`n").Replace('{{IMPORT}}', $Import).TrimEnd()
    return ("$StartMark`n$body`n$EndMark").Replace("`n", $Nl)
}

function Remove-Block([string]$Text) {
    $s = $Text.IndexOf($StartMark)
    if ($s -lt 0) { return $Text }
    $e = $Text.IndexOf($EndMark, $s)
    if ($e -lt 0) { return $Text }
    $after = $Text.Substring($e + $EndMark.Length)
    if ($after.StartsWith("`r`n")) { $after = $after.Substring(2) } elseif ($after.StartsWith("`n")) { $after = $after.Substring(1) }
    $before = $Text.Substring(0, $s)
    if ($before.EndsWith("`r`n`r`n")) { $before = $before.Substring(0, $before.Length - 2) }
    elseif ($before.EndsWith("`n`n")) { $before = $before.Substring(0, $before.Length - 1) }
    return $before + $after
}

function Get-Frontmatter([string]$Path) {
    $fields = [ordered]@{}
    $lines = (Read-Text $Path) -split "`n"
    if ($lines.Count -lt 3 -or $lines[0].TrimEnd("`r") -ne '---') { return $null }
    for ($i = 1; $i -lt $lines.Count; $i++) {
        $line = $lines[$i].TrimEnd("`r")
        if ($line -eq '---') { return $fields }
        if ($line -cmatch '^([A-Za-z][A-Za-z0-9_-]*):\s*(.*)$') { $fields[$Matches[1]] = $Matches[2] }
    }
    return $null
}

function Invoke-Install {
    if (-not (Test-Path -LiteralPath (Join-Path $Payload 'skills'))) { throw "Run this from the unzipped Harness Check folder (missing $Payload)." }
    $payloadSkills = @(Get-ChildItem -LiteralPath (Join-Path $Payload 'skills') -Directory | ForEach-Object { $_.Name } | Sort-Object)
    $hasRouter = Test-Path -LiteralPath (Join-Path $Payload 'router.md')
    New-Item -ItemType Directory -Force -Path $SkillsDir, $Data | Out-Null
    $m = Read-Manifest
    if (-not $m.ContainsKey('version')) {
        $backup = Join-Path $Data ('backup\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        New-Item -ItemType Directory -Force -Path (Join-Path $backup 'skills') | Out-Null
        $m['scope'] = $Scope
        $m['backup'] = $backup
        if (Test-Path -LiteralPath $Memory) {
            $m['memory_existed'] = '1'
            Copy-Item -LiteralPath $Memory -Destination (Join-Path $backup 'CLAUDE.md')
        } else {
            $m['memory_existed'] = '0'
        }
        $pre = @()
        foreach ($s in $payloadSkills) {
            $t = Join-Path $SkillsDir $s
            if (Test-Path -LiteralPath $t) {
                $pre += $s
                Copy-Item -LiteralPath $t -Destination (Join-Path $backup "skills\$s") -Recurse
            }
        }
        $m['preexisting'] = ($pre -join ' ')
    }
    $m['version'] = (Read-Text (Join-Path $Payload 'VERSION')).Trim()
    $old = @()
    if ($m.ContainsKey('skills')) { $old = @($m['skills'] -split ' ' | Where-Object { $_ }) }
    foreach ($s in $old) {
        if ($payloadSkills -notcontains $s) {
            $t = Join-Path $SkillsDir $s
            if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t -Recurse -Force }
        }
    }
    foreach ($s in $payloadSkills) {
        $t = Join-Path $SkillsDir $s
        if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t -Recurse -Force }
        Copy-Item -LiteralPath (Join-Path $Payload "skills\$s") -Destination $t -Recurse
    }
    $m['skills'] = ($payloadSkills -join ' ')
    if ($hasRouter) {
        $cat = Join-Path $Data 'catalog.md'
        $shipped = Join-Path $Payload 'catalog.md'
        $shippedSha = Get-Sha $shipped
        if (-not (Test-Path -LiteralPath $cat)) {
            Copy-Item -LiteralPath $shipped -Destination $cat
        } else {
            $current = Get-Sha $cat
            if ($current -ne $shippedSha) {
                if ($m.ContainsKey('catalog_sha') -and $current -eq $m['catalog_sha']) {
                    Copy-Item -LiteralPath $shipped -Destination $cat -Force
                } else {
                    Copy-Item -LiteralPath $shipped -Destination (Join-Path $Data 'catalog.default.md') -Force
                    Write-Host "Kept your edited catalog.md; the shipped version is in catalog.default.md"
                }
            }
        }
        $m['catalog_sha'] = $shippedSha
        if (Test-Path -LiteralPath $Memory) { $text = Read-Text $Memory } else { $text = '' }
        if ($text.Contains("`r`n")) { $nl = "`r`n" } else { $nl = "`n" }
        $block = Get-Block $nl
        $s = $text.IndexOf($StartMark)
        $e = -1
        if ($s -ge 0) { $e = $text.IndexOf($EndMark, $s) }
        if ($s -ge 0 -and $e -ge 0) {
            $text = $text.Substring(0, $s) + $block + $text.Substring($e + $EndMark.Length)
        } elseif ($text.Length -eq 0) {
            $text = $block + $nl
        } else {
            if (-not $text.EndsWith("`n")) { $text += $nl }
            $text += $nl + $block + $nl
        }
        Write-Text $Memory $text
    }
    Write-Manifest $m
    Write-Host "Installed Harness Check $($m['version']) ($Scope): $($payloadSkills.Count) skills in $SkillsDir"
    if ($hasRouter) { Write-Host "Router block in $Memory loads $Import (your catalog: $(Join-Path $Data 'catalog.md'))" }
    Write-Host "Backup of what was there before: $($m['backup'])"
}

function Invoke-Uninstall {
    $m = Read-Manifest
    $hasBlock = (Test-Path -LiteralPath $Memory) -and (Read-Text $Memory).Contains($StartMark)
    if (-not $m.ContainsKey('version') -and -not $hasBlock) { Write-Host 'Harness Check is not installed here.'; return 0 }
    if ($hasBlock) {
        $text = Remove-Block (Read-Text $Memory)
        if ($text.Trim().Length -eq 0 -and $m['memory_existed'] -eq '0') { Remove-Item -LiteralPath $Memory -Force }
        else { Write-Text $Memory $text }
    }
    foreach ($s in @($m['skills'] -split ' ' | Where-Object { $_ })) {
        $t = Join-Path $SkillsDir $s
        if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t -Recurse -Force }
    }
    foreach ($s in @($m['preexisting'] -split ' ' | Where-Object { $_ })) {
        $src = Join-Path $m['backup'] "skills\$s"
        if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $SkillsDir $s) -Recurse }
    }
    foreach ($d in @($SkillsDir, $Base)) {
        if (($d -ne $Base -or $Scope -eq 'Project') -and (Test-Path -LiteralPath $d) -and -not (Get-ChildItem -LiteralPath $d -Force)) {
            Remove-Item -LiteralPath $d -Force
        }
    }
    $cat = Join-Path $Data 'catalog.md'
    if ((Test-Path -LiteralPath $cat) -and $m['backup'] -and (Get-Sha $cat) -ne $m['catalog_sha']) {
        Copy-Item -LiteralPath $cat -Destination (Join-Path $m['backup'] 'catalog.yours.md') -Force
        Write-Host "Your edited catalog was saved to $(Join-Path $m['backup'] 'catalog.yours.md')"
    }
    if (Test-Path -LiteralPath $Data) {
        Get-ChildItem -LiteralPath $Data -Force | Where-Object { $_.Name -ne 'backup' } | Remove-Item -Recurse -Force
        if (-not (Test-Path -LiteralPath (Join-Path $Data 'backup'))) { Remove-Item -LiteralPath $Data -Recurse -Force }
    }
    Write-Host "Removed Harness Check. Backup kept at $($m['backup'])"
    return 0
}

function Invoke-Check {
    $script:fail = 0
    function Pass([string]$Msg) { Write-Host "ok    $Msg" }
    function Fail([string]$Msg) { Write-Host "FAIL  $Msg"; $script:fail++ }
    $m = Read-Manifest
    if (-not $m.ContainsKey('version')) { Fail "not installed in $Base (no manifest)"; Write-Host "`nFAIL"; return 1 }
    Pass "manifest: Harness Check $($m['version'])"
    $skills = @($m['skills'] -split ' ' | Where-Object { $_ })
    foreach ($s in $skills) {
        $file = Join-Path $SkillsDir "$s\SKILL.md"
        if (-not (Test-Path -LiteralPath $file)) { Fail "$s`: SKILL.md missing"; continue }
        $fm = Get-Frontmatter $file
        if ($null -eq $fm) { Fail "$s`: no frontmatter"; continue }
        $bad = @($fm.Keys | Where-Object { $AllowedKeys -notcontains $_ })
        if ($fm['name'] -ne $s) { Fail "$s`: name '$($fm['name'])' does not match the folder" }
        elseif (-not $fm['description'] -or $fm['description'].Length -gt 1024) { Fail "$s`: description missing or over 1024 characters" }
        elseif ($bad.Count -gt 0) { Fail "$s`: keys outside the Agent Skills spec: $($bad -join ', ')" }
        else { Pass "skill $s" }
    }
    $cat = Join-Path $Data 'catalog.md'
    if (Test-Path -LiteralPath $cat) {
        if (-not (Test-Path -LiteralPath $Memory)) { Fail "router: $Memory missing" }
        else {
            $text = Read-Text $Memory
            $starts = [regex]::Matches($text, [regex]::Escape($StartMark)).Count
            $ends = [regex]::Matches($text, [regex]::Escape($EndMark)).Count
            if ($starts -ne 1 -or $ends -ne 1) { Fail "router: expected one marked block in CLAUDE.md, found $starts start / $ends end markers" }
            elseif (-not $text.Contains($Import)) { Fail "router: import line $Import missing from the block" }
            else { Pass "router block loads $Import" }
        }
        $spec = $Import.Substring(1)
        if ($spec.StartsWith('~/')) { $target = Join-Path $HOME $spec.Substring(2) }
        elseif (-not [System.IO.Path]::IsPathRooted($spec)) { $target = Join-Path (Split-Path -Parent $Memory) $spec }
        else { $target = $spec }
        if (Test-Path -LiteralPath $target) { Pass "catalog found" } else { Fail "catalog not found at $target" }
        $named = @([regex]::Matches((Read-Text $cat), '\b(os-[a-z-]+|harness-check)\b') | ForEach-Object { $_.Value } | Sort-Object -Unique)
        $missing = @($named | Where-Object { -not (Test-Path -LiteralPath (Join-Path $SkillsDir $_)) })
        if ($missing.Count -gt 0) { Fail "catalog routes to skills that are not installed: $($missing -join ', ')" }
        else { Pass "catalog routes only to installed skills ($($named.Count))" }
    }
    if ($script:fail -gt 0) { Write-Host "`nFAIL: $($script:fail) problem(s)"; return 1 }
    Write-Host "`nPASS"
    return 0
}

if ($Check) { $code = Invoke-Check }
elseif ($Uninstall) { $code = Invoke-Uninstall }
else { Invoke-Install; $code = Invoke-Check }
exit $code
