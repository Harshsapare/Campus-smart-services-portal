
@echo off
cd /d "C:\Users\my pc\Desktop\Harsha\Campus-smart-services-portal-master"

echo. >> attendance_log.txt
echo ======================================== >> attendance_log.txt
echo Task started: %date% %time% >> attendance_log.txt

".venv\Scripts\python.exe" manage.py generate_daily_attendance >> attendance_log.txt 2>&1

set "RESULT=%ERRORLEVEL%"

echo Exit code: %RESULT% >> attendance_log.txt
echo Task finished: %date% %time% >> attendance_log.txt
echo ======================================== >> attendance_log.txt

exit /b %RESULT%
