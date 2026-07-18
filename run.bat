@echo off
chcp 65001 >nul
title Книжный магазин

echo ==============================
echo   Книжный магазин
echo ==============================
echo.

:: Проверяем и устанавливаем зависимости
echo [1/2] Проверка зависимостей...
pip install flask flask-login flask-bcrypt flask-sqlalchemy apscheduler -q
if %errorlevel% neq 0 (
    echo Ошибка при установке зависимостей!
    pause
    exit /b 1
)

:: Запускаем сервер
echo [2/2] Запуск сервера...
echo.
echo Открой в браузере: http://localhost:3000
echo.
python app.py

pause
