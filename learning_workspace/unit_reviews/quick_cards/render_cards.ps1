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
    Text 'PYTHON × AGENT  /  UNIT 00–01' 80 48 24 'Accent' -Bold -MaxWidth 950
    Text "$Number / 06" 1190 45 30 'Muted' -Mono -MaxWidth 170
    Text $Title 80 105 62 'Ink' -Bold -MaxWidth 1280
    Text $Subtitle 82 198 32 'Muted' -MaxWidth 1270
    Rule 80 1829 1360 1829
    Text '个人复习速查 · 源自单元 0–1 笔记' 80 1850 23 'Muted'
    Text '整理于 2026.11.26' 1110 1850 23 'Muted' -MaxWidth 260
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

# 01 · 环境与运行位置
Start-Card '01' '先确认：用哪个 Python？' '解释器、环境与输入位置，要分别确认。'
Box 80 280 620 220 'White'
Text '解释器' 112 308 42 'Accent' -Bold
Para '真正执行代码的程序，常见文件名为 python.exe。' 112 378 550 36 -MaxHeight 110
Box 724 280 636 220 'White'
Text '项目环境 .venv' 756 308 42 'Accent' -Bold
Para '项目选用的解释器与依赖库。运行时明确使用它。' 756 378 564 36 -MaxHeight 110
Text '这个项目的运行入口' 82 548 40 -Bold
Code @('.\.venv\Scripts\python.exe') 80 612 1280 44 62
Text '在项目根目录执行 · 版本 3.12.15（笔记快照 2026.11.19）' 110 757 31 'Muted' -MaxWidth 1200
Text '看到提示符，就知道代码写在哪里' 82 835 40 -Bold
Box 80 902 1280 352 'White'
Text 'PS C:\...>' 112 935 38 'Accent' -Mono -MaxWidth 300
Text 'PowerShell：输入启动命令' 440 935 36 -MaxWidth 865
Rule 112 1005 1328 1005
Text '>>>' 112 1040 38 'Accent' -Mono -MaxWidth 300
Text 'Python 交互窗口：逐行写 Python' 440 1040 36 -MaxWidth 865
Rule 112 1110 1328 1110
Text '*.py' 112 1145 38 'Accent' -Mono -MaxWidth 300
Text 'IDEA 编辑区：写代码，再运行文件' 440 1145 36 -MaxWidth 865
Text '在 PowerShell 中核对路径' 82 1300 40 -Bold
Code @(
    '.\.venv\Scripts\python.exe --version',
    '.\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"'
) 80 1368 1280 32 54
Text '第一行看版本，第二行看真实解释器路径。' 110 1565 30 'Muted' -MaxWidth 1220
Box 80 1640 1280 140 'Soft'
Para '终端 python、py 启动器、IDEA 可能选到不同版本；以 sys.executable 的实际路径为准。' 112 1663 1216 35 -MaxHeight 110
Save-Card '01-python-environment.png'

# 02 · 工程角色与通信层次
Start-Card '02' 'Agent 工程：谁负责什么？' '模型提出意图，程序校验、执行并管理状态。'
Box 80 280 1280 512 'White'
$roles = @(
    @('模型', '把自然语言变成结构化意图'),
    @('工具', '执行地点、天气、路线等具体能力'),
    @('工作流', '组织校验、状态、工具执行与回答'),
    @('MCP', '约定工具发现、参数和调用方式'),
    @('FastAPI', '提供网页、会话与 HTTP API')
)
for ($i = 0; $i -lt $roles.Count; $i++) {
    $y = 306 + $i * 94
    Text $roles[$i][0] 112 $y 37 'Accent' -Bold -MaxWidth 230
    Text $roles[$i][1] 370 ($y + 2) 36 'Ink' -MaxWidth 950
    if ($i -lt 4) { Rule 112 ($y + 72) 1328 ($y + 72) }
}
Text '本项目的连接层次' 82 842 40 -Bold
Box 280 912 880 108 'Soft'
Text '浏览器' 626 937 40 -Bold -MaxWidth 280
Arrow 720 1028 720 1074
Text 'HTTP' 770 1035 28 'Accent' -Mono
Box 280 1082 880 108 'White'
Text 'FastAPI 后端' 569 1107 40 -Bold -MaxWidth 440
Arrow 720 1198 720 1244
Text '程序编排' 770 1205 28 'Muted'
Box 280 1252 880 108 'White'
Text '工作流 / MCP Gateway' 466 1277 40 -Bold -MaxWidth 680
Arrow 720 1368 720 1414
Text 'MCP / STDIO' 770 1375 28 'Accent' -Mono
Box 280 1422 880 108 'Soft'
Text '工具子进程' 586 1447 40 -Bold -MaxWidth 440
Arrow 720 1538 720 1584
Text 'live：HTTP' 770 1545 28 'Accent' -Mono
Box 280 1592 880 108 'White'
Text '高德等业务接口' 550 1617 40 -Bold -MaxWidth 560
Text 'demo 使用教学数据；多个工具服务可以由同一个应用组织。' 85 1751 32 'Muted' -MaxWidth 1270
Save-Card '02-agent-map.png'

# 03 · 对象、形参、返回值
Start-Card '03' '一次函数调用，数据怎么走？' 'Request 是类；request 是对象变量；result 接收返回字典。'
$flowRows = @(
    @('01', '先定义 Request 类', '字段：city、days；使用前先定义或导入。'),
    @('02', '创建 request 对象', 'Request(city="北京", days=3)'),
    @('03', '调用 describe(request)', '函数参数指向传入对象，读取 request.city。'),
    @('04', 'return 交回字典', '{"city": "北京"}  →  交给 result'),
    @('05', 'print(result) 显示内容', "屏幕输出：{'city': '北京'}")
)
for ($i = 0; $i -lt $flowRows.Count; $i++) {
    $y = 280 + $i * 224
    Box 80 $y 1280 178 $(if ($i -eq 2) { 'Soft' } else { 'White' })
    Text $flowRows[$i][0] 112 ($y + 25) 42 'Accent' -Mono -Bold
    Text $flowRows[$i][1] 212 ($y + 24) 40 'Ink' -Bold -MaxWidth 1080
    Text $flowRows[$i][2] 212 ($y + 97) 33 'Muted' -MaxWidth 1080
    if ($i -lt 4) { Arrow 720 ($y + 187) 720 ($y + 216) }
}
Box 80 1430 1280 170 'Code'
Text 'request.city' 112 1460 39 'CodeText' -Mono -MaxWidth 430
Text '读取对象属性' 700 1460 36 'CodeText'
Text 'result["city"]' 112 1527 39 'CodeText' -Mono -MaxWidth 490
Text '读取字典中的键' 700 1527 36 'CodeText'
Para '形参名与函数体必须一致；函数不会自动读取 main 的局部变量。return 交回数据，print 才负责显示。' 85 1655 1270 36 -MaxHeight 120
Save-Card '03-data-flow.png'

# 04 · 条件、循环与 JSON
Start-Card '04' '校验 → 循环 → 返回 → JSON' '先决定业务规则，再看正常数据怎样形成结果。'
Code @(
    'if request.days < 1:',
    '    raise ValueError("days 必须是正数")',
    '',
    'labels = []',
    'for day in range(1, request.days + 1):',
    '    labels.append(f"第{day}天")',
    '',
    'return {',
    '    "city": request.city,',
    '    "labels": labels,',
    '}'
) 80 280 1280 35 48
Box 80 921 620 170 'White'
Text 'range(3)' 112 946 39 'Accent' -Mono -Bold
Text '0、1、2' 112 1010 42 -Bold
Box 724 921 636 170 'White'
Text 'range(1, 4)' 756 946 39 'Accent' -Mono -Bold
Text '1、2、3' 756 1010 42 -Bold
Text '终点不包含；要取到 days，终点就写 days + 1。' 86 1124 35 'Muted' -MaxWidth 1270
Text '把字典转成 JSON 字符串' 82 1210 40 -Bold
Code @(
    'import json',
    'text = json.dumps(result, ensure_ascii=False)'
) 80 1275 1280 36 53
Box 80 1490 1280 132 'White'
Text 'Python' 112 1514 31 'Muted' -Mono
Text 'True / None' 112 1558 38 -Mono -Bold
Arrow 540 1561 650 1561
Text 'JSON' 720 1514 31 'Muted' -Mono
Text 'true / null' 720 1558 38 -Mono -Bold
Text 'labels 要显式放进返回字典。' 85 1650 35 'Ink' -MaxWidth 1270
Text 'json.dumps 返回字符串，原 result 仍是字典。' 85 1700 35 'Ink' -MaxWidth 1270
Text 'ensure_ascii=False 让中文直接显示。' 85 1750 35 'Ink' -MaxWidth 1270
Save-Card '04-loop-and-json.png'

# 05 · 诊断与异常控制流
Start-Card '05' '报错时，先看哪一处？' '先看最后一行的错误类型，再回到出错的代码行。'
$errorRows = @(
    @('NameError', '名字找不到：定义、拼写、形参作用域'),
    @('AttributeError', '对象没有这个属性：days 写成了 day'),
    @('KeyError', '字典没有这个键：返回值中缺少 labels'),
    @('TypeError', '本轮：漏走 return，result=None 后取键'),
    @('IndentationError', '缩进结构不合法：if 后缺少缩进块'),
    @('ValueError', '业务参数不合格：例如 days < 1')
)
Box 80 280 1280 670 'White'
for ($i = 0; $i -lt $errorRows.Count; $i++) {
    $y = 307 + $i * 104
    Text $errorRows[$i][0] 112 $y 34 'Accent' -Mono -Bold -MaxWidth 395
    Para $errorRows[$i][1] 552 ($y - 2) 770 31 -LineHeight 43 -MaxHeight 90
    if ($i -lt 5) { Rule 112 ($y + 81) 1328 ($y + 81) }
}
Text '要处理的调用，放进 try 里' 82 998 40 -Bold
Code @(
    'try:',
    '    describe(Request(city="北京", days=0))',
    'except ValueError as error:',
    '    print("输入错误", error)',
    '',
    'print("程序结束")'
) 80 1066 1280 36 49
Para '匹配的异常 → 进入 except。正常返回 → 跳过 except。最后的 print 与 try 对齐，两条已完成的路径都会继续到它。' 85 1469 1270 35 -MaxHeight 160
Box 80 1673 1280 121 'AmberSoft'
Text '.get("ctiy") 返回 None，不代表城市字段有效。' 112 1703 35 'Amber' -Bold -MaxWidth 1216
Save-Card '05-errors-and-exceptions.png'

# 06 · 内外层与两个复制实验
Start-Card '06' '复制实验：改内容，还是换引用？' '先分清外层字典、内层字典，以及最终取到的字符串。'
Code @(
    'state = {',
    '    "route": {"mode": "driving"}',
    '}'
) 80 280 1280 39 55
Text 'state：外层字典' 112 545 34 'Accent' -Bold
Text 'state["route"]：内层字典' 610 545 34 'Accent' -Bold -MaxWidth 720
Text 'state["route"]["mode"] → 字符串 "driving"' 112 596 28 'Muted' -MaxWidth 1216

# 初始引用关系：外层 A/B 共用内层 X，深复制拥有独立 Y。
Box 80 638 330 92 'White'
Text 'state / alias' 112 661 34 -Mono -Bold -MaxWidth 280
Box 80 794 330 92 'White'
Text 'shallow' 112 817 34 -Mono -Bold -MaxWidth 280
Box 80 950 330 92 'White'
Text 'deep' 112 973 34 -Mono -Bold -MaxWidth 280
Box 510 638 280 92 'Soft'
Text '外层字典 A' 548 661 34 -Bold -MaxWidth 220
Box 510 794 280 92 'Soft'
Text '外层字典 B' 548 817 34 -Bold -MaxWidth 220
Box 510 950 280 92 'Soft'
Text '外层字典 C' 548 973 34 -Bold -MaxWidth 220
Arrow 420 684 496 684
Arrow 420 840 496 840
Arrow 420 996 496 996
Box 950 696 410 126 'AmberSoft'
Text '共享内层 X' 1010 712 35 'Amber' -Bold -MaxWidth 330
Text 'mode = driving' 1005 768 29 'Amber' -Mono -MaxWidth 340
Box 950 934 410 126 'White'
Text '独立内层 Y' 1010 950 35 'Accent' -Bold -MaxWidth 330
Text 'mode = driving' 1005 1006 29 'Accent' -Mono -MaxWidth 340
Arrow 800 684 936 733
Arrow 800 840 936 787
Arrow 800 996 936 996

Text '1  改内层内容' 85 1110 32 'Accent' -Bold
Text 'state["route"]["mode"] = "walking"' 410 1111 31 -Mono -MaxWidth 940
Text '2  换外层引用' 85 1174 32 'Accent' -Bold
Text 'state["route"] = {"mode": "walking"}' 410 1175 31 -Mono -MaxWidth 940

Box 80 1263 1280 300 'White'
$xs = @(112, 422, 650, 878, 1106)
$head = @('只修改 state', 'state', 'alias', 'shallow', 'deep')
for ($i = 0; $i -lt 5; $i++) {
    Text $head[$i] $xs[$i] 1286 30 'Muted' -Bold -MaxWidth $(if ($i -eq 0) { 285 } else { 205 })
}
Rule 112 1345 1328 1345
Text '实验 1' 112 1373 34 -Bold
Text '实验 2' 112 1463 34 -Bold
$result1 = @('walking', 'walking', 'walking', 'driving')
$result2 = @('walking', 'walking', 'driving', 'driving')
for ($i = 0; $i -lt 4; $i++) {
    Text $result1[$i] $xs[$i + 1] 1375 31 $(if ($result1[$i] -eq 'walking') { 'Accent' } else { 'Muted' }) -Mono -Bold -MaxWidth 205
    Text $result2[$i] $xs[$i + 1] 1465 31 $(if ($result2[$i] -eq 'walking') { 'Accent' } else { 'Muted' }) -Mono -Bold -MaxWidth 205
}
Text '浅复制：外层独立，内层最初共享。' 85 1611 36 'Ink' -MaxWidth 1270
Text '深复制：本例中两层独立，副本本身仍可修改。' 85 1666 36 'Ink' -MaxWidth 1270
Text '每次从 driving 重跑，只启用一种修改；共享可变对象会影响历史。' 85 1756 31 'Muted' -MaxWidth 1270
Save-Card '06-copy-experiments.png'

# 总览图：六张完整卡片的缩略图，便于选择主题。
$script:W = 1488
$script:H = 1392
$script:Bmp = [System.Drawing.Bitmap]::new($script:W, $script:H)
$script:Bmp.SetResolution(160,160)
$script:G = [System.Drawing.Graphics]::FromImage($script:Bmp)
$script:G.Clear((Color 'Bg'))
$script:G.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$script:G.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$script:G.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
Text '单元 0–1 · 六张核心速查图' 36 30 44 'Ink' -Bold -MaxWidth 1416
Text '打开单张 PNG，可查看完整代码与说明。' 38 91 24 'Muted' -MaxWidth 1416
for ($i = 0; $i -lt $script:Generated.Count; $i++) {
    $sourceImage = [System.Drawing.Image]::FromFile($script:Generated[$i])
    $x = 36 + ($i % 3) * 482
    $y = 150 + [Math]::Floor($i / 3) * 627
    $script:G.DrawImage($sourceImage, [System.Drawing.Rectangle]::new($x, $y, 452, 603))
    $sourceImage.Dispose()
}
$overview = Join-Path $OutputDirectory '00-overview.png'
$script:Bmp.Save($overview, [System.Drawing.Imaging.ImageFormat]::Png)
$script:G.Dispose()
$script:Bmp.Dispose()
Write-Output $overview
foreach ($font in $script:FontCache.Values) { $font.Dispose() }
$script:Fmt.Dispose()
