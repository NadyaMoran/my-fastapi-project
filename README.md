\# my-fastapi-project



Два микросервиса на FastAPI:

\- \*\*todo\_app\*\* — CRUD для списка задач (SQLite).

\- \*\*shorturl\_app\*\* — сокращение URL и редирект (SQLite).



\## Локальный запуск без Docker



```powershell

cd todo\_app

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

pip install -r requirements.txt

uvicorn main:app --reload --port 8000

