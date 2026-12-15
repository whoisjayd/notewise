# Install NoteWise with uv. Safe to run again: it upgrades.
#
#   NOTEWISE_VERSION   install exactly this version

# A function, so that `irm ... | iex` leaves the session's settings alone and a
# failure does not close the window.
function Install-NoteWise {
    $ErrorActionPreference = "Stop"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
        if ($LASTEXITCODE -ne 0) { throw "The uv installer failed." }
        $env:Path = "$(Join-Path $HOME '.local\bin');$env:Path"
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw "uv is not on PATH. Open a new terminal and run this again."
    }

    $package = if ($env:NOTEWISE_VERSION) { "notewise==$($env:NOTEWISE_VERSION)" } else { "notewise>=2" }
    uv tool install --python 3.13 --upgrade --compile-bytecode $package
    if ($LASTEXITCODE -ne 0) { throw "Installation failed. Close any program running notewise and try again." }
    # Only now: a failed install must leave 1.x working.
    Remove-OldNoteWise
    uv tool update-shell | Out-Null

    Write-Host ""
    Write-Host "NoteWise is installed. To connect it to your coding agents, run:"
    Write-Host "  notewise setup"
    Write-Host "Open a new terminal first if the command is not found."
}

# 1.x unpacked a standalone binary into its own folder on PATH. Left there, it
# would hide the new command. Notes and settings in ~/.notewise are not touched.
function Remove-OldNoteWise {
    $directory = if ($env:NOTEWISE_INSTALL_DIR) { $env:NOTEWISE_INSTALL_DIR }
    else { Join-Path $env:LOCALAPPDATA "Programs\NoteWise" }

    # Only a folder that is unmistakably the old bundle is deleted.
    $isOldBundle = (Test-Path (Join-Path $directory "notewise.exe")) -and
        (Test-Path (Join-Path $directory "_internal"))
    if (-not $isOldBundle) { return }

    Remove-Item -LiteralPath $directory -Recurse -Force
    Remove-FromUserPath $directory
    Write-Host "Removed the NoteWise 1.x binary from $directory"
}

# Edits the registry value itself: reading it through .NET expands %VARS%, and
# writing that back would freeze them for good.
function Remove-FromUserPath($Directory) {
    $key = Get-Item "HKCU:\Environment"
    $raw = $key.GetValue("Path", "", "DoNotExpandEnvironmentNames")
    $entries = @($raw.Split(";") | Where-Object { $_ })
    $kept = @($entries | Where-Object {
            [Environment]::ExpandEnvironmentVariables($_).TrimEnd("\") -ne $Directory.TrimEnd("\")
        })
    if ($kept.Count -eq $entries.Count) { return }

    Set-ItemProperty "HKCU:\Environment" -Name Path -Value ($kept -join ";") -Type $key.GetValueKind("Path")
}

Install-NoteWise
