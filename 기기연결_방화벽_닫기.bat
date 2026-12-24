@echo off
chcp 65001 >nul
rem 구름: 기기연결_방화벽_열기.bat 이 만든 방화벽 규칙을 지웁니다(되돌리기). 다른 규칙은 건드리지 않습니다.
net session >nul 2>&1
if errorlevel 1 (
  echo 관리자 허용 창이 뜹니다. [예]를 눌러 주세요.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
netsh advfirewall firewall delete rule name="Gureum Device Link"
netsh advfirewall firewall delete rule name="Gureum Device Link (Tailscale)" >nul 2>&1
echo.
echo 지웠습니다. 이제 다른 기기는 이 PC 의 구름에 붙을 수 없습니다(구름 설정의 연결도 함께 꺼 두세요).
pause
