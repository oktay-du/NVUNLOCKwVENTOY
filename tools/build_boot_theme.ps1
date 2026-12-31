# Render the fixed GRUB menu background. Coordinates match Matrix/theme.txt.
# GRUB draws the live menu and timeout over the plain panels at boot.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if (Test-Path -LiteralPath $OutputPath) { throw 'Choose an unused PNG path.' }
$canvas = [Drawing.Bitmap]::new(1280,960,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g = [Drawing.Graphics]::FromImage($canvas)
$resources = [Collections.Generic.List[IDisposable]]::new()
function New-ThemeBrush([string]$Color) {
    $brush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($Color))
    $resources.Add($brush)
    return $brush
}
function New-ThemeFont([string]$Family, [int]$Pixels) {
    $font = [Drawing.Font]::new($Family,$Pixels,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
    $resources.Add($font)
    return $font
}
try {
    $g.Clear([Drawing.ColorTranslator]::FromHtml('#07121e'))
    $mint=New-ThemeBrush '#69e6c0'
    $blue=New-ThemeBrush '#79a8ff'
    $white=New-ThemeBrush '#f5f8fc'
    $dark=New-ThemeBrush '#101d2b'
    $border=New-ThemeBrush '#2d4558'
    $muted=New-ThemeBrush '#aabfd2'
    $mono=New-ThemeFont 'Consolas' 15
    $small=New-ThemeFont 'Consolas' 21
    $title=New-ThemeFont 'Segoe UI' 45
    $palette = @('#092329','#0a3033','#0b403d','#14584e','#25836e','#4ab69b') |
        ForEach-Object { New-ThemeBrush $_ }
    $seed=[Random]::new(787)
    $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    for ($x=4; $x -lt 1280; $x+=17) {
        $offset=$seed.Next(22)
        $period=$seed.Next(17,33)
        for ($row=0; $row -lt 57; $row++) {
            $y=17*$row
            if ($x -ge 98 -and $x -le 1170 -and $y -ge 64 -and $y -lt 888) { continue }
            $step=($row+$offset)%$period
            if ($step -gt 15) { continue }
            $ink=$palette[[int][Math]::Floor(5*[Math]::Pow($step/15,2))]
            $g.DrawString([string]$seed.Next(2),$mono,$ink,$x,$y)
        }
    }
    $g.FillRectangle($border,125,181,1030,575)
    $g.FillRectangle($dark,127,183,1026,571)
    $g.DrawString('///',$title,$mint,124,88)
    $g.DrawString('NVUNLOCK',$title,$white,195,88)
    $g.DrawString('wVENTOY',$title,$mint,453,88)
    $g.DrawString('UEFI  /  BOOT MENU',$small,$blue,925,109)
    $g.DrawString('AUTOBOOT',$small,$mint,130,776)
    $g.DrawString('UP / DOWN   Select entry',$small,$muted,130,843)
    $g.DrawString('ENTER   Start',$small,$muted,980,843)
    $canvas.Save([IO.Path]::GetFullPath($OutputPath),[Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($resource in $resources) { $resource.Dispose() }
    $g.Dispose()
    $canvas.Dispose()
}
