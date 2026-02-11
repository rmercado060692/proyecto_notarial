# Sistema Nacional de Validación Notarial

Sistema de validación preventiva de documentos notariales basado en reglas configurables y scoring de riesgo.

## Estructura del Proyecto

- `backend/app/main.py`: Punto de entrada de la aplicación FastAPI.
- `backend/app/models.py`: Modelos de base de datos (SQLAlchemy).
- `backend/app/core/rules_engine.py`: Motor de reglas que evalúa documentos contra condiciones JSON.
- `backend/app/schemas.py`: Esquemas de datos Pydantic.

## Requisitos

- Python 3.11+
- PostgreSQL (opcional, usa SQLite por defecto para desarrollo)

## Instalación y Ejecución

1.  Crear entorno virtual:
    ```bash
    python -m venv venv
    .\venv\Scripts\Activate
    ```

2.  Instalar dependencias:
    ```bash
    pip install -r backend/requirements.txt
    ```

3.  Ejecutar el servidor:
    ```bash
    cd backend
    uvicorn app.main:app --reload
    ```

4.  Acceder a la documentación API:
    - Swagger UI: `http://127.0.0.1:8000/docs`

## Funcionalidades Implementadas

- **Carga de Documentos**: Soporte para archivos `.docx`.
- **Motor de Reglas**: Evaluación de reglas configurables (JSON) contra el texto del documento.
- **Scoring**: Cálculo de puntaje de riesgo y nivel de riesgo (BAJO, MEDIO, ALTO, CRÍTICO).
- **Persistencia**: Almacenamiento de documentos, reglas y resultados de validación en base de datos.
