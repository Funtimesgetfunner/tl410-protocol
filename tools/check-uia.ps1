$ErrorActionPreference = 'SilentlyContinue'
Write-Host "=== AutoLaser process ==="
$p = Get-Process AutoLaser
if ($p) {
    $p | ForEach-Object { Write-Host ("  pid=" + $_.Id + " responding=" + $_.Responding + " title='" + $_.MainWindowTitle + "'") }
} else {
    Write-Host "  not running"
}

Write-Host ""
Write-Host "=== UI automation availability ==="
try {
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    Write-Host "  UIAutomation: OK"
    $root = [System.Windows.Automation.AutomationElement]::RootElement
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::NameProperty, 'AutoLaser')
    $w = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
    if ($w) {
        Write-Host ("  window found: '" + $w.Current.Name + "'")
        Write-Host ("  class: " + $w.Current.ClassName)
        # enumerate top-level children so we can find menus/buttons
        $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
        $child = $walker.GetFirstChild($w)
        $n = 0
        while ($child -and $n -lt 40) {
            Write-Host ("    [" + $n + "] " + $child.Current.ControlType.ProgrammaticName + " name='" + $child.Current.Name + "' class=" + $child.Current.ClassName)
            $child = $walker.GetNextSibling($child)
            $n++
        }
    } else {
        Write-Host "  AutoLaser window not found as a child of root"
        # try enumerating all top-level windows
        $all = $root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
        foreach ($e in $all) {
            if ($e.Current.Name -match 'AutoLaser|TopWisdom|Laser') {
                Write-Host ("    candidate: '" + $e.Current.Name + "' class=" + $e.Current.ClassName)
            }
        }
    }
} catch {
    Write-Host ("  UIAutomation FAILED: " + $_.Exception.Message)
}

Write-Host ""
Write-Host "=== existing .out files anywhere quick ==="
@('C:\AutoLaser\work','C:\AutoLaser\file','D:\') | ForEach-Object {
    if (Test-Path $_) {
        Get-ChildItem $_ -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue -Depth 3 |
            Select-Object -First 10 | ForEach-Object { Write-Host ("  " + $_.FullName + "  " + $_.Length) }
    }
}
Write-Host "DONE"
