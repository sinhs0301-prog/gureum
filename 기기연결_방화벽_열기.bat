@echo off
chcp 65001 >nul
rem 구름: 폰·다른 기기 연결에 쓰는 포트 하나를 윈도우 방화벽에서 엽니다.
rem   - 개인 네트워크(집)에서만, 구름을 돌리는 프로그램만, 같은 공유기에 물린 기기만 들어올 수 있게 엽니다. 공용 네트워크는 열지 않습니다.
rem   - 설정에서 '집 밖에서도 쓰기'를 켜 두었으면 테일스케일 주소에서 오는 것도 같은 포트로 엽니다.
rem   - 관리자 허용 창이 뜨면 [예]를 눌러 주세요. 되돌리려면 기기연결_방화벽_닫기.bat 을 실행하세요.
cd /d "%~dp0"
net session >nul 2>&1
if errorlevel 1 (
  echo 관리자 허용 창이 뜹니다. [예]를 눌러 주세요.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
if "%GUREUM_PYTHON%"=="" set "GUREUM_PYTHON=python"
set "GPORT="
for /f "usebackq tokens=1-4 delims=|" %%a in (`"%GUREUM_PYTHON%" -X utf8 기기관문.py`) do (
  set "GPORT=%%a"
  set "GPROG=%%b"
  set "GFAR=%%c"
  set "GTAIL=%%d"
)
if "%GPORT%"=="" goto :fail
if "%GPORT%"=="0" goto :fail
netsh advfirewall firewall delete rule name="Gureum Device Link" >nul 2>&1
netsh advfirewall firewall delete rule name="Gureum Device Link (Tailscale)" >nul 2>&1
netsh advfirewall firewall add rule name="Gureum Device Link" dir=in action=allow protocol=TCP localport=%GPORT% profile=private remoteip=localsubnet program="%GPROG%"
if errorlevel 1 goto :fail
if "%GFAR%"=="1" netsh advfirewall firewall add rule name="Gureum Device Link (Tailscale)" dir=in action=allow protocol=TCP localport=%GPORT% profile=private remoteip=%GTAIL% program="%GPROG%"
echo.
echo 열었습니다: 포트 %GPORT% - 개인 네트워크에서만 - 프로그램 %GPROG%
echo 집 와이파이가 윈도우에서 '공용 네트워크'로 되어 있으면 붙지 않습니다. 설정 - 네트워크에서 '개인'으로 바꿔 주세요.
pause
exit /b
:fail
echo 열지 못했습니다. 구름 설정에서 '폰·다른 기기 연결'을 먼저 켠 뒤 다시 실행해 주세요.
pause
