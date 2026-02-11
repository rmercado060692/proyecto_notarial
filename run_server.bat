@echo off
echo --- Sistema Nacional de Validacion Notarial ---
echo Instalando dependencias necesarias...
pip install -r backend/requirements.txt

echo.
echo Iniciando el servidor backend...
echo Puede acceder a la documentacion en: http://127.0.0.1:8000/docs
echo.
cd backend
uvicorn app.main:app --reload
pause
