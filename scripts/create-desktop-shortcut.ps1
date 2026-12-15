$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Desktop')) 'PAW V0.1 Alpha.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = "$root\.venv\Scripts\pythonw.exe"
$shortcut.Arguments = '-m app.desktop'
$shortcut.WorkingDirectory = $root
$shortcut.Description = '启动 PAW V0.1 Alpha 本地桌面应用'
$shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,220"
$shortcut.Save()
Write-Host "快捷方式已创建：$shortcutPath"
