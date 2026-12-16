# ProgressTrack — Streamlit prototype

Features: member/admin login, forced first-login password change, admin account management, sales entry, daily dashboard, date-range reports with CSV export, and team suggestions.

Initial password for all nine supplied accounts: `123123`. Every account must change it at first login. Admin: `moabitech@gmail.com`.

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Open the local URL Streamlit prints (normally http://localhost:8501).

## Deploy
Push the files to GitHub. In https://share.streamlit.io choose Create app, select the repository, branch `main`, and main file path `streamlit_app.py`, then Deploy.

## Important database warning
This version uses SQLite for prototyping. Do not rely on the app's local filesystem as permanent shared business storage on Community Cloud. Before entering important sales data, connect a persistent managed database such as PostgreSQL and arrange backups. Do not commit `.db` files or secrets to GitHub.
