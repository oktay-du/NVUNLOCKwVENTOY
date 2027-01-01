Describe 'NVUNLOCKwVENTOY PowerShell' {
  It 'Start.ps1 parses (PS5.1 + PS7 syntax)' {
    $tokens=$null;$errors=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
      (Join-Path $PSScriptRoot '..\..\src\Start.ps1'),[ref]$tokens,[ref]$errors)
    $errors.Count | Should -Be 0
  }
  It 'Start.ps1 enables Python JIT by default' {
    (Get-Content (Join-Path $PSScriptRoot '..\..\src\Start.ps1') -Raw) |
      Should -Match 'PYTHON_JIT'
  }
}
