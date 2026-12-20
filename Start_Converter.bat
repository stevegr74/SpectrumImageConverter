@echo off
cd /d "%~dp0"
set "CONVERTER_PYTHON=python"
python -c "import sys" >nul 2>&1
if errorlevel 1 set "CONVERTER_PYTHON=py"
%CONVERTER_PYTHON% -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 (
 echo Python 3.11 or newer is required.
 pause
 exit /b 1
)
%CONVERTER_PYTHON% -c "import PIL, cv2; assert int(PIL.__version__.split('.')[0]) == 13" >nul 2>&1
if errorlevel 1 (
 echo Installing converter dependencies...
 %CONVERTER_PYTHON% -m pip install -r "%~dp0requirements.txt"
 if errorlevel 1 (echo Dependency installation failed. & pause & exit /b 1)
)
%CONVERTER_PYTHON% spectrum_converter.py
if errorlevel 1 pause
