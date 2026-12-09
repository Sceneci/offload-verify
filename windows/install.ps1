# Offload Verify by abharfilms - Windows installer (per-user, no admin needed)
$ErrorActionPreference = 'Stop'
$src  = $PSScriptRoot
$dest = Join-Path $env:LOCALAPPDATA 'Programs\Offload Verify'
Write-Host ''
Write-Host '  Offload Verify  -  by abharfilms  (https://abharfilms.com)' -ForegroundColor Green
Write-Host '  Installing to:' $dest
Write-Host ''

Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$dest*" } | Stop-Process -Force
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Copy-Item (Join-Path $src '*') $dest -Recurse -Force
Get-ChildItem $dest -Recurse -File | Unblock-File

$py     = Join-Path $dest 'runtime\pythonw.exe'
$script = Join-Path $dest 'app\offload_verify.py'
$icon   = Join-Path $dest 'app\assets\icon.ico'

$shell = New-Object -ComObject WScript.Shell
foreach ($dir in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    $lnk = $shell.CreateShortcut((Join-Path $dir 'Offload Verify.lnk'))
    $lnk.TargetPath       = $py
    $lnk.Arguments        = "-s `"$script`""
    $lnk.WorkingDirectory = $dest
    $lnk.IconLocation     = "$icon,0"
    $lnk.Description      = 'Offload Verify by abharfilms'
    $lnk.Save()
}

# Show in Settings > Apps with publisher abharfilms (and an Uninstall button)
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\OffloadVerify'
New-Item $key -Force | Out-Null
$props = @{
    DisplayName     = 'Offload Verify'
    DisplayVersion  = '__VERSION__'
    Publisher       = 'abharfilms'
    URLInfoAbout    = 'https://abharfilms.com'
    HelpLink        = 'https://abharfilms.com'
    DisplayIcon     = $icon
    InstallLocation = $dest
    UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$dest\uninstall.ps1`""
}
foreach ($k in $props.Keys) { Set-ItemProperty -Path $key -Name $k -Value $props[$k] }
Set-ItemProperty -Path $key -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $key -Name NoRepair -Value 1 -Type DWord

Write-Host '  Done! Shortcuts were added to the Desktop and the Start menu.' -ForegroundColor Green
Start-Process $py -ArgumentList "-s `"$script`"" -WorkingDirectory $dest
