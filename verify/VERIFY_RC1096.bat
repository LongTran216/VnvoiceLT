@echo off
setlocal
cd /d "%~dp0"
echo [RC1096] Compile source...
python -m compileall -q src\vnvoice
if errorlevel 1 goto :fail
echo [RC1096] Run targeted smart timeline and legacy regression...
set PYTHONPATH=src
python -m pytest -q tests\test_rc1096_smart_av_timeline.py tests\test_rc1096_smart_timeline_allocation.py tests\test_rc1093_slideshow_manifest_integrity.py tests\test_rc905_source_timeline.py tests\test_rc908_timeline_viewport.py
if errorlevel 1 goto :fail
echo [RC1096] PASS. Run full repository regression before production promotion.
exit /b 0
:fail
echo [RC1096] FAILED. Review output above.
exit /b 1
