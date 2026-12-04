$ErrorActionPreference = "Stop"
$root = "C:\IBM\ai_project\data-reconciliation-platform"
$out = "$root\.bob\tmp\v4\shots"
Remove-Item "$out\*" -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $out | Out-Null
$src = "$root\output\HIERARCHICAL_reconciliation_20261126102947.xlsx"
$tmp = "$root\.bob\tmp\v4\wb_copy.xlsx"
$geo = @{}

# Scale font, column widths and row heights so the capture is crisp when shown large.
function ScaleSheet($ws, $F) {
    if ($F -eq 1.0) { return }
    $base = [double]$ws.Range("A2").Font.Size
    $ws.Cells.Font.Size = [math]::Round($base * $F * 2) / 2
    $ur = $ws.UsedRange
    foreach ($c in $ur.Columns) {
        if (-not $c.EntireColumn.Hidden) { $c.EntireColumn.ColumnWidth = $c.EntireColumn.ColumnWidth * $F }
    }
    foreach ($r in $ur.Rows) {
        if (-not $r.EntireRow.Hidden) { $r.EntireRow.RowHeight = [math]::Min(409, $r.EntireRow.RowHeight * $F) }
    }
}

function Shot($sheet, $addr, $name) {
    $sheet.Activate()
    $rng = $sheet.Range($addr)
    $rng.CopyPicture(1, 2)
    $co = $sheet.ChartObjects().Add(0, 0, $rng.Width + 2, $rng.Height + 2)
    $co.Chart.ChartArea.Format.Line.Visible = 0
    $co.Activate()
    $co.Chart.Paste()
    $co.Chart.Export("$out\$name.png", "PNG") | Out-Null
    $co.Delete()
    $cols = @(); foreach ($c in $rng.Columns) { $cols += ,@([double]($c.Left - $rng.Left), [double]$c.Width, [string]$c.Address($false,$false)) }
    $rows = @(); foreach ($r in $rng.Rows)    { $rows += ,@([double]($r.Top - $rng.Top), [double]$r.Height, [int]$r.Row) }
    $script:geo[$name] = @{ w = $rng.Width; h = $rng.Height; cols = $cols; rows = $rows }
}

function Fresh($xl) {
    Copy-Item $src $tmp -Force
    return $xl.Workbooks.Open($tmp)
}

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
$xl.ErrorCheckingOptions.NumberAsText = $false
try {
    # run-result columns, zoomed
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    ScaleSheet $ws 1.5
    $null = Shot $ws "A1:F8" "runcols"
    $wb.Close($false)

    # source blocks, native size
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    $null = Shot $ws "G1:M4" "src1"
    $null = Shot $ws "N1:S4" "src2"
    $null = Shot $ws "T1:Z4" "src3"
    $wb.Close($false)

    # summary sheet, zoomed
    $wb = Fresh $xl; $sm = $wb.Worksheets.Item("Summary")
    ScaleSheet $sm 1.5
    $null = Shot $sm "A1:B17" "summary"
    $wb.Close($false)

    # details column
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    $ws.Range("B:B").EntireColumn.Hidden = $true
    $ws.Range("E:F").EntireColumn.Hidden = $true
    $ws.Range("G:Z").EntireColumn.Hidden = $true
    $ws.Range("6:6").EntireRow.Hidden = $true
    $ws.Columns("AA").ColumnWidth = 98
    ScaleSheet $ws 1.2
    $null = Shot $ws "A1:AA8" "details"
    $wb.Close($false)

    # matched / missing records
    $wb = Fresh $xl; $ws = $wb.Worksheets.Item("Reconciliation_Results")
    $ws.Range("2:63").EntireRow.Hidden = $true
    $ws.Range("65:101").EntireRow.Hidden = $true
    $ws.Range("103:105").EntireRow.Hidden = $true
    foreach ($c in "B:B","H:M","O:S","U:Z","AA:AA") { $ws.Range($c).EntireColumn.Hidden = $true }
    ScaleSheet $ws 1.15
    $null = Shot $ws "A1:T106" "missing"
    $wb.Close($false)
} finally {
    $xl.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
$geo | ConvertTo-Json -Depth 6 | Set-Content "$out\geometry.json" -Encoding UTF8
