$ErrorActionPreference = "Stop"
$root = "C:\IBM\ai_project\data-reconciliation-platform"
$out = "$root\.bob\tmp\v4\shots"
$src = "$root\output\HIERARCHICAL_reconciliation_20261126102947.xlsx"
$tmp = "$root\.bob\tmp\v4\wb_copy2.xlsx"
Copy-Item $src $tmp -Force
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false
$xl.ErrorCheckingOptions.NumberAsText = $false
try {
    $wb = $xl.Workbooks.Open($tmp)
    $ws = $wb.Worksheets.Item("Reconciliation_Results")
    foreach ($c in "B:B","G:Z","AA:AA") { $ws.Range($c).EntireColumn.Hidden = $true }
    $ws.Range("A1:F106").AutoFilter(3, "N") | Out-Null
    $f = 1.5
    $ws.Cells.Font.Size = [math]::Round([double]$ws.Range("A2").Font.Size * $f * 2) / 2
    foreach ($c in $ws.Range("A1:F1").Columns) { $c.EntireColumn.ColumnWidth = $c.EntireColumn.ColumnWidth * $f }
    $ws.Range("1:12").EntireRow.RowHeight = 21 * $f
    $ws.Activate()
    $rng = $ws.Range("A1:F6")
    $rng.CopyPicture(1, 2)
    $co = $ws.ChartObjects().Add(0, 0, $rng.Width + 2, $rng.Height + 2)
    $co.Chart.ChartArea.Format.Line.Visible = 0
    $co.Activate(); $co.Chart.Paste()
    $co.Chart.Export("$out\filtered.png", "PNG") | Out-Null
    $co.Delete()
    Write-Output ("filtered {0} x {1}" -f $rng.Width, $rng.Height)
    $wb.Close($false)
} finally { $xl.Quit(); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
