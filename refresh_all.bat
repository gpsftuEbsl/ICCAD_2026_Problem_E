@echo off
echo Refreshing all visualizer charts...

for %%i in (0 1 2 3 4) do (
    echo [%%i/4] Drawing case%%i...
    python visualizer.py "output\2026 ICCAD_case.case%%i.cfg"
)

echo.
echo All charts refreshed!
pause
