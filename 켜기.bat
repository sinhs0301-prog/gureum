@echo off
chcp 65001 >nul
rem 구름(공개판 시험) 켜기 - 이 PC 안에서만 돕니다. 끄려면 이 창을 닫거나 화면의 설정에서 [구름 끄기]를 누르세요.
rem 파이썬 자리를 바꾸려면 GUREUM_PYTHON, 포트는 GUREUM_PORT, 사용자 자료 폴더는 GUREUM_DATA 환경변수로 정합니다.
cd /d "%~dp0"
if "%GUREUM_PYTHON%"=="" set "GUREUM_PYTHON=python"
"%GUREUM_PYTHON%" -X utf8 구름_본체.py --열기
if errorlevel 1 pause
