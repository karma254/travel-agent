param([string]$ContentPath,[string]$OutputDirectory,[string]$SeriesTitle = '单元 3 · 我的易错点复查',[string]$FooterText = '从当前这一轮开始跟读，每次取值后写下类型与值。')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$cards = Get-Content -LiteralPath $ContentPath -Raw -Encoding utf8 | ConvertFrom-Json
function Ink($hex) { [Drawing.ColorTranslator]::FromHtml($hex) }
function Font($size,$bold=$false) {
    $weight = if ($bold) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }
    [Drawing.Font]::new('Microsoft YaHei',$size,$weight,[Drawing.GraphicsUnit]::Pixel)
}
function Text($value,$x,$y,$size,$color,$bold=$false) {
    $font = Font $size $bold
    $brush = [Drawing.SolidBrush]::new((Ink $color))
    $script:g.DrawString($value,$font,$brush,[Drawing.PointF]::new($x,$y))
    $font.Dispose()
    $brush.Dispose()
}
function Wrap($value,$size,$maxWidth) {
    $font = Font $size
    $lines = [Collections.Generic.List[string]]::new()
    foreach ($sourceLine in ($value -split "\n")) {
        if ($sourceLine -eq '') { $lines.Add(''); continue }
        $current = ''
        foreach ($character in $sourceLine.ToCharArray()) {
            $candidate = $current + $character
            if ($g.MeasureString($candidate,$font).Width -gt $maxWidth -and $current.Length -gt 0) {
                $lines.Add($current)
                $current = [string]$character
            } else { $current = $candidate }
        }
        $lines.Add($current)
    }
    $font.Dispose()
    return ,$lines.ToArray()
}
$index = 0
foreach ($card in $cards) {
    $index++
    $bmp = [Drawing.Bitmap]::new(1200,1570)
    $script:g = [Drawing.Graphics]::FromImage($bmp)
    $g.Clear((Ink '#F7F5EF'))
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $brush = [Drawing.SolidBrush]::new((Ink '#183C39'))
    $g.FillRectangle($brush,0,0,1200,230)
    $brush.Dispose()
    Text $SeriesTitle 54 28 27 '#BFE4D2' $true
    Text $card[1] 54 80 45 '#FFFFFF' $true
    $subtitle = Wrap $card[2] 26 1080
    $sy = 153
    foreach ($line in $subtitle) { Text $line 54 $sy 26 '#E0E9E3'; $sy += 37 }
    if ($sy -gt 229) { throw "Subtitle overflow: $($card[0])" }
    $panelY = 258
    foreach ($panel in $card[3]) {
        $brush = [Drawing.SolidBrush]::new((Ink '#FFFFFF'))
        $g.FillRectangle($brush,42,$panelY,1116,397)
        $brush.Dispose()
        Text $panel[0] 64 ($panelY+18) 31 '#163E38' $true
        $lines = Wrap $panel[1] 26 1064
        if ($lines.Count -gt 9) { throw "Panel overflow: $($card[0]) / $($panel[0]) ($($lines.Count))" }
        $ty = $panelY + 73
        foreach ($line in $lines) { Text $line 66 $ty 26 '#233E3A'; $ty += 34 }
        $panelY += 417
    }
    Text $FooterText 56 1520 23 '#46635B'
    Text ("{0:00} / {1:00}" -f $index,$cards.Count) 1008 1518 24 '#46635B' $true
    $bmp.Save((Join-Path $OutputDirectory ($card[0]+'.png')),[Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose()
    $bmp.Dispose()
}
Write-Output ("Generated {0} cards" -f $index)

