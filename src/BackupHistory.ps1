# User data survives replacement of the installed program and temporary extraction.
function New-NvHistoryPath {
    param([ValidateSet('Settings','USB','Asus','Tests','AsusReports')][string]$Kind)
    $root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'NVUNLOCKwVENTOY\Backups'
    $folder = Join-Path $root $Kind
    [void][IO.Directory]::CreateDirectory($folder)
    foreach ($part in @((Split-Path $root -Parent), $root, $folder)) {
        if ((Get-Item -LiteralPath $part -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Unexpected link in backup path $part"
        }
    }
    $name = 'NV-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')
    if ($Kind -in 'Tests','AsusReports') { $name += '.txt' }
    return Join-Path $folder $name
}

function Complete-NvHistory {
    param([string]$Current)
    $root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'NVUNLOCKwVENTOY\Backups'
    $folder = Split-Path $Current -Parent
    if ((Split-Path $folder -Parent) -ne $root -or (Split-Path $folder -Leaf) -notin 'Settings','USB','Asus','Tests','AsusReports') {
        throw 'Unexpected retention directory'
    }
    $item = Get-Item -LiteralPath $Current -Force -ErrorAction Stop
    if ($item.PSIsContainer) {
        if (!(Get-ChildItem -LiteralPath $Current -Force -File -Recurse | Select-Object -First 1)) {
            # Only discard empty scaffolding created by this run.
            $empty = @(Get-ChildItem -LiteralPath $Current -Force -Directory -Recurse | Sort-Object FullName -Descending)
            foreach ($dir in $empty) { [IO.Directory]::Delete($dir.FullName) }
            [IO.Directory]::Delete($Current)
            return
        }
        [IO.File]::WriteAllText((Join-Path $Current '.nv-complete'), '1')
    }
    $history = Get-ChildItem -LiteralPath $folder -Force | Where-Object {
        !($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
        $_.PSIsContainer -eq $item.PSIsContainer -and
        (($_.PSIsContainer -and $_.Name -match '^NV-\d{8}-\d{6}-\d{7}$' -and
          (Test-Path -LiteralPath (Join-Path $_.FullName '.nv-complete') -PathType Leaf)) -or
         (!$_.PSIsContainer -and $_.Name -match '^NV-\d{8}-\d{6}-\d{7}\.txt$'))
    }
    foreach ($old in @($history | Sort-Object Name -Descending | Select-Object -Skip 5)) {
        if ($old.FullName -eq $Current -or (Resolve-Path -LiteralPath $old.FullName).Path -ne (Join-Path $folder $old.Name)) { continue }
        if ($old.PSIsContainer) {
            if (Get-ChildItem -LiteralPath $old.FullName -Recurse -Force -Attributes ReparsePoint -ErrorAction Stop) { continue }
            Remove-Item -LiteralPath $old.FullName -Force -Recurse -ErrorAction Stop
        } else {
            Remove-Item -LiteralPath $old.FullName -Force -ErrorAction Stop
        }
    }
}
