#Requires -Version 5.1
<#
.SYNOPSIS
  Installs and starts the Figma AI Copilot Local CLI Bridge (127.0.0.1:9444)
  and optionally wires figma-console-mcp into installed desktop AI clients on Windows.
#>

$ErrorActionPreference = "Stop"

$BridgeDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoDir = Split-Path -Parent $BridgeDir
$DaemonPy = Join-Path $BridgeDir "bridge_daemon.py"
$LogFile = Join-Path $env:TEMP "figma_bridge.log"

function Resolve-Python {
  foreach ($candidate in @("python", "python3", "py")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
  }
  return $null
}

$PythonBin = Resolve-Python
if (-not $PythonBin) {
  Write-Host "ERROR: Python 3.9+ not found in PATH. Install Python from https://www.python.org/downloads/ and retry." -ForegroundColor Red
  exit 1
}

Write-Host "Starting Figma AI Copilot Bridge on http://127.0.0.1:9444 ..." -ForegroundColor Cyan

# 1. Start bridge_daemon.py in the background (hidden window)
$PythonW = Join-Path (Split-Path -Parent $PythonBin) "pythonw.exe"
$Runner = if (Test-Path $PythonW) { $PythonW } else { $PythonBin }

Start-Process -FilePath $Runner -ArgumentList "`"$DaemonPy`"" -WindowStyle Hidden
Write-Host "Bridge started in background (log: $LogFile)" -ForegroundColor Green

# 2. Register per-user Startup shortcut so the bridge auto-starts on Windows login
try {
  $StartupDir = [Environment]::GetFolderPath("Startup")
  $ShortcutPath = Join-Path $StartupDir "FigmaAICopilotBridge.lnk"
  $Shell = New-Object -ComObject WScript.Shell
  $Shortcut = $Shell.CreateShortcut($ShortcutPath)
  $Shortcut.TargetPath = $Runner
  $Shortcut.Arguments = "`"$DaemonPy`""
  $Shortcut.WorkingDirectory = $RepoDir
  $Shortcut.WindowStyle = 7
  $Shortcut.Description = "Figma AI Copilot Local CLI Bridge (127.0.0.1:9444)"
  $Shortcut.Save()
  Write-Host "Auto-start shortcut created: $ShortcutPath" -ForegroundColor Green
} catch {
  Write-Host "Note: Could not create Startup shortcut ($($_.Exception.Message)). You can run python bridge\bridge_daemon.py manually." -ForegroundColor Yellow
}

# 3. Optionally auto-configure figma-console-mcp in installed AI clients when npx is present
$NpxCmd = Get-Command "npx" -ErrorAction SilentlyContinue
if ($NpxCmd) {
  $ConfigTargets = @(
    @{ Name = "Claude Desktop"; Path = Join-Path $env:APPDATA "Claude\claude_desktop_config.json" },
    @{ Name = "Cursor";         Path = Join-Path $env:USERPROFILE ".cursor\mcp.json" },
    @{ Name = "Antigravity";    Path = Join-Path $env:USERPROFILE ".gemini\antigravity\mcp_config.json" }
  )

  foreach ($Target in $ConfigTargets) {
    $ParentDir = Split-Path -Parent $Target.Path
    if (-not (Test-Path $ParentDir) -and -not (Test-Path $Target.Path)) {
      continue
    }
    try {
      $Data = @{}
      if (Test-Path $Target.Path) {
        $Raw = Get-Content -Path $Target.Path -Raw -Encoding UTF8
        if ($Raw.Trim().Length -gt 0) {
          $Parsed = $Raw | ConvertFrom-Json
          foreach ($Prop in $Parsed.PSObject.Properties) {
            $Data[$Prop.Name] = $Prop.Value
          }
        }
      }
      if (-not $Data.ContainsKey("mcpServers") -or $null -eq $Data["mcpServers"]) {
        $Data["mcpServers"] = @{}
      }
      $Servers = @{}
      if ($Data["mcpServers"] -is [hashtable]) {
        $Servers = $Data["mcpServers"]
      } else {
        foreach ($Prop in $Data["mcpServers"].PSObject.Properties) {
          $Servers[$Prop.Name] = $Prop.Value
        }
      }
      if (-not $Servers.ContainsKey("figma-console")) {
        $Servers["figma-console"] = @{
          command = "npx"
          args = @("-y", "figma-console-mcp@latest")
          env = @{ ENABLE_MCP_APPS = "true" }
        }
        $Data["mcpServers"] = $Servers
        $Data | ConvertTo-Json -Depth 10 | Set-Content -Path $Target.Path -Encoding UTF8
        Write-Host "Auto-wired figma-console-mcp into $($Target.Name) ($($Target.Path))" -ForegroundColor Green
      } else {
        Write-Host "figma-console-mcp already configured in $($Target.Name)" -ForegroundColor DarkGray
      }
    } catch {
      Write-Host "Warning: Could not update $($Target.Name): $($_.Exception.Message)" -ForegroundColor Yellow
    }
  }
} else {
  Write-Host "Note: npx not found; skipping optional figma-console-mcp auto-config." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "All set! In Figma Desktop:" -ForegroundColor Cyan
Write-Host "  Plugins -> Development -> Import plugin from manifest... -> $(Join-Path $RepoDir 'manifest.json')"
