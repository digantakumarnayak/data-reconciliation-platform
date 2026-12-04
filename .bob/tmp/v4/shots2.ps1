$ErrorActionPreference = "Stop"
$root = "C:\IBM\ai_project\data-reconciliation-platform"
$out = "$root\.bob\tmp\v4\shots"
$src = "$root\output\HIERARCHICAL_reconciliation_20261126102947.xlsx"
$tmp = "$root\.bob\tmp\v4\wb_copy3.xlsx"
$geo = @{}

function ScaleSheet($ws, $F) {
    $base = [double]$ws.Range("A2").Font.Size
    $ws.Cells.Font.Size = [math]::Round($base * $F * 2) / 2
    foreach ($c in $ws.UsedRange.Columns) {
        if (-not $c.EntireColumn.Hidden) { $c.EntireColumn.ColumnWidth = $c.EntireColumn.ColumnWidth * $F }
    }
    foreach ($r in $ws.Range("1:12").Rows) { $r.EntireRow.RowHeight = [math]::Min(409, $r.EntireRow.RowHeight * $F) }
}

function Shot($sheet, $addr, $name) {
    $sheet.Activate()
    $rng = $sheet.Range($addr)
    $rng.CopyPicture(1, 2)
    $co = $sheet.ChartObjects().Add(0, 0, $rng.Width + 2, $rng.Height + 2)
    $co.Chart.ChartArea.Format.Line.Visible = 0
    $co.Activate(); $co.Chart.Paste()
    $co.Chart.Export("$out\$name.png", "PNG") | Out-Null
    $co.Delete()
    $cols = @(); foreach ($c in $rng.Columns) { $cols += ,@([double]($c.Left - $rng.Left), [double]$c.Width, [string]$c.Address($false,$false)) }
    $rows = @(); foreach ($r in $rng.Rows)    { $rows += ,@([double]($r.Top - $rng.Top), [double]$r.Height, [int]$r.Row) }
    $script:geo[$name] = @{ w = $rng.Width; h = $rng.Height; cols = $cols; rows = $rows }
}

function Fresh($xl) { Copy-Item $src $tmp -Force; return $xl.Workbooks.Open($tmp) }

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false
$xl.ErrorCheckingOptions.NumberAsText = $false
try {
    # per-source blocks: hide the empty notes/remarks and the date column so the key fields are readable
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    foreach ($c in "H:H","M:M","O:O","U:U","Z:Z") { $ws.Range($c).EntireColumn.Hidden = $true }
    ScaleSheet $ws 1.5
    Shot $ws "G1:M4" "src1z"
    Shot $ws "N1:S4" "src2z"
    Shot $ws "T1:Z4" "src3z"
    $wb.Close($false)

    # filtered view: Match Flag = N
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    foreach ($c in "B:B","G:Z","AA:AA") { $ws.Range($c).EntireColumn.Hidden = $true }
    $ws.Range("A1:F106").AutoFilter(3, "N") | Out-Null
    ScaleSheet $ws 1.5
    Shot $ws "A1:F6" "filtered"
    $wb.Close($false)
} finally {
    $xl.Quit(); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
$geo | ConvertTo-Json -Depth 6 | Set-Content "$out\geometry2.json" -Encoding UTF8
