@echo off
echo Running full recalculation for all cases...

for %%i in (0 1 2 3 4) do (
    echo.
    echo ========================================
    echo [%%i/4] Solving case%%i...
    python solver.py "E_testcase_20260618\testcase - upload - 20260618\2026 ICCAD_case.case%%i.csv" "output\2026 ICCAD_case.case%%i.cfg"
    
    echo [%%i/4] Drawing case%%i...
    python visualizer.py "output\2026 ICCAD_case.case%%i.cfg"
)

echo.
echo ========================================
echo All cases recalculated and charts refreshed!
pause
