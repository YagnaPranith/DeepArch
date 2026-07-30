# AutoPilot ML

An all-local AutoML platform built with FastAPI, MySQL and a custom responsive frontend. Day 1 delivers account access, project workspace, and dataset upload/history foundations.

## Run locally

1. Create a MySQL database: `CREATE DATABASE autopilot_ml;`
2. Copy `.env.example` to `.env` and update `DATABASE_URL` and `SECRET_KEY`.
3. Create a virtual environment, install `pip install -r requirements.txt`, then run `uvicorn app.main:app --reload`.
4. Visit `http://127.0.0.1:8000`.

Uploaded files are kept outside this repository in the `DATA_STORAGE_DIR` configured in `.env` (default: `C:/AutoPilotMLData`). Each user has a dedicated `<username>-<user-id>/` folder there. File metadata, projects, and users live in MySQL.
