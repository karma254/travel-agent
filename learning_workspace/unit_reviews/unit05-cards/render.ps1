param(
    [string]$OutputDirectory = $PSScriptRoot
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$script:W = 1440
$script:H = 1920
$script:Palette = @{
    Bg = '#F4F7F5'
    Ink = '#183442'
    Muted = '#586C74'
    Accent = '#137F75'
    Soft = '#E3F0EA'
    Line = '#D3E1D9'
    White = '#FFFFFF'
    Code = '#183442'
    CodeText = '#EEF6F1'
    Amber = '#AD6226'
    AmberSoft = '#FCF0DF'
    Red = '#AD4944'
}
$script:Fmt = [System.Drawing.StringFormat]::GenericTypographic.Clone()
$script:Fmt.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap
$script:FontCache = @{}
$script:Generated = [System.Collections.Generic.List[string]]::new()

function Color([string]$Value) {
    if ($script:Palette.ContainsKey($Value)) { $Value = $script:Palette[$Value] }
    return [System.Drawing.ColorTranslator]::FromHtml($Value)
}

function Font([int]$Size, [bool]$Bold = $false, [bool]$Mono = $false) {
    $key = "$Size-$Bold-$Mono"
    if (-not $script:FontCache.ContainsKey($key)) {
        $family = if ($Mono) { 'Consolas' } else { 'Microsoft YaHei' }
        $style = if ($Bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
        $script:FontCache[$key] = [System.Drawing.Font]::new($family, $Size, $style, [System.Drawing.GraphicsUnit]::Pixel)
    }
    return $script:FontCache[$key]
}

function Text {
    param(
        [string]$Value, [single]$X, [single]$Y, [int]$Size = 38,
        [string]$Fill = 'Ink', [switch]$Bold, [switch]$Mono,
        [single]$MaxWidth = 0
    )
    $font = Font $Size $Bold.IsPresent $Mono.IsPresent
    $measure = $script:G.MeasureString($Value, $font, 10000, $script:Fmt)
    if ($MaxWidth -gt 0 -and $measure.Width -gt $MaxWidth + 2) {
        throw "Text exceeds width ($($measure.Width) > $MaxWidth): $Value"
    }
    if ($X -lt 0 -or $Y -lt 0 -or ($X + $measure.Width) -gt $script:W + 2 -or ($Y + $measure.Height) -gt $script:H) {
        throw "Text outside canvas: $Value"
    }
    $brush = [System.Drawing.SolidBrush]::new((Color $Fill))
    $script:G.DrawString($Value, $font, $brush, $X, $Y, $script:Fmt)
    $brush.Dispose()
}

function Para {
    param(
        [string]$Value, [single]$X, [single]$Y, [single]$Width,
        [int]$Size = 36, [string]$Fill = 'Ink', [switch]$Bold,
        [single]$LineHeight = 0, [single]$MaxHeight = 10000
    )
    if ($LineHeight -eq 0) { $LineHeight = [single]($Size * 1.52) }
    $font = Font $Size $Bold.IsPresent $false
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($paragraph in [regex]::Split($Value, '\r?\n')) {
        $line = ''
        foreach ($character in $paragraph.ToCharArray()) {
            $candidate = $line + $character
            $measure = $script:G.MeasureString($candidate, $font, 10000, $script:Fmt)
            if ($measure.Width -gt $Width -and $line.Length -gt 0) {
                $lines.Add($line)
                $line = [string]$character
            } else {
                $line = $candidate
            }
        }
        $lines.Add($line)
    }
    if ($lines.Count * $LineHeight -gt $MaxHeight + 1) {
        throw "Paragraph exceeds height: $Value"
    }
    for ($i = 0; $i -lt $lines.Count; $i++) {
        Text $lines[$i] $X ($Y + $i * $LineHeight) $Size $Fill -Bold:$Bold.IsPresent -MaxWidth $Width
    }
}

function Box {
    param([single]$X, [single]$Y, [single]$Width, [single]$Height, [string]$Fill = 'White', [single]$Radius = 24)
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $diameter = $Radius * 2
    $path.AddArc($X, $Y, $diameter, $diameter, 180, 90)
    $path.AddArc($X + $Width - $diameter, $Y, $diameter, $diameter, 270, 90)
    $path.AddArc($X + $Width - $diameter, $Y + $Height - $diameter, $diameter, $diameter, 0, 90)
    $path.AddArc($X, $Y + $Height - $diameter, $diameter, $diameter, 90, 90)
    $path.CloseFigure()
    $brush = [System.Drawing.SolidBrush]::new((Color $Fill))
    $script:G.FillPath($brush, $path)
    $brush.Dispose()
    $path.Dispose()
}

function Rule([single]$X1, [single]$Y1, [single]$X2, [single]$Y2, [string]$Fill = 'Line', [single]$Width = 2) {
    $pen = [System.Drawing.Pen]::new((Color $Fill), $Width)
    $script:G.DrawLine($pen, $X1, $Y1, $X2, $Y2)
    $pen.Dispose()
}

function Arrow([single]$X1, [single]$Y1, [single]$X2, [single]$Y2, [string]$Fill = 'Accent') {
    $pen = [System.Drawing.Pen]::new((Color $Fill), 4)
    $cap = [System.Drawing.Drawing2D.AdjustableArrowCap]::new(5, 6, $true)
    $pen.CustomEndCap = $cap
    $script:G.DrawLine($pen, $X1, $Y1, $X2, $Y2)
    $pen.Dispose()
    $cap.Dispose()
}

function Code {
    param(
        [string[]]$Lines, [single]$X, [single]$Y, [single]$Width,
        [int]$Size = 34, [single]$LineHeight = 48,
        [single]$Padding = 32
    )
    $height = 2 * $Padding + $Lines.Count * $LineHeight
    Box $X $Y $Width $height 'Code'
    for ($i = 0; $i -lt $Lines.Count; $i++) {
        Text $Lines[$i] ($X + $Padding) ($Y + $Padding + $i * $LineHeight) $Size 'CodeText' -Mono -MaxWidth ($Width - 2 * $Padding)
    }
}

function Start-Card([string]$Number, [string]$Title, [string]$Subtitle) {
    $script:Bmp = [System.Drawing.Bitmap]::new($script:W, $script:H)
    $script:Bmp.SetResolution(160,160)
    $script:G = [System.Drawing.Graphics]::FromImage($script:Bmp)
    $script:G.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $script:G.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $script:G.Clear((Color 'Bg'))
    $brush = [System.Drawing.SolidBrush]::new((Color 'Accent'))
    $script:G.FillRectangle($brush, 0, 0, $script:W, 10)
    $brush.Dispose()
    Text 'PYTHON × AGENT  /  UNIT 05' 80 48 24 'Accent' -Bold -MaxWidth 950
    Text "$Number / 08" 1190 45 30 'Muted' -Mono -MaxWidth 170
    Text $Title 80 105 62 'Ink' -Bold -MaxWidth 1280
    Text $Subtitle 82 198 32 'Muted' -MaxWidth 1270
    Rule 80 1829 1360 1829
    Text '第五单元 · 对话实录与个人易错点' 80 1850 23 'Muted'
    Text '整理于 2026.12.03' 1110 1850 23 'Muted' -MaxWidth 260
}

function Save-Card([string]$Name) {
    $path = Join-Path $OutputDirectory $Name
    $script:Bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $script:Generated.Add($path)
    $script:G.Dispose()
    $script:Bmp.Dispose()
    Write-Output $path
}

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null


$cards = Get-Content (Join-Path $PSScriptRoot 'cards.json') -Raw | ConvertFrom-Json
for ($n = 0; $n -lt $cards.Count; $n++) {
    $card = $cards[$n]
    Start-Card ($n + 1).ToString('00') $card.title $card.subtitle
    for ($b = 0; $b -lt 4; $b++) {
        $y = 285 + $b * 365
        $fill = if ($b -eq 3) { 'Soft' } else { 'White' }
        Box 80 $y 1280 335 $fill
        Text $card.blocks[$b][0] 112 ($y + 28) 41 'Accent' -Bold -MaxWidth 1216
        Para $card.blocks[$b][1] 112 ($y + 105) 1216 37 -LineHeight 58 -MaxHeight 215
    }
    Save-Card $card.file
}
$thumbW = 360
$thumbH = 480
$overview = [System.Drawing.Bitmap]::new(1440, 960)
$og = [System.Drawing.Graphics]::FromImage($overview)
$og.Clear((Color 'Bg'))
for ($n = 0; $n -lt $cards.Count; $n++) {
    $img = [System.Drawing.Image]::FromFile((Join-Path $OutputDirectory $cards[$n].file))
    $og.DrawImage($img, ($n % 4) * $thumbW, [math]::Floor($n / 4) * $thumbH, $thumbW, $thumbH)
    $img.Dispose()
}
$overview.Save((Join-Path $OutputDirectory '00-overview.png'), [System.Drawing.Imaging.ImageFormat]::Png)
$og.Dispose()
$overview.Dispose()
Compress-Archive -Path (Join-Path $OutputDirectory '*.png') -DestinationPath (Join-Path $OutputDirectory 'unit05-cards.zip') -Force
