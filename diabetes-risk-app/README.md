# Diabetes Risk Prediction Using Machine Learning (engineering mini-project)

Status: Backend complete and tested (auth, role-based access, patient/doctor/admin APIs, ML prediction). React frontend (login, patient, doctor and admin dashboards) is included.

> Educational project. Predictions are estimates, NOT medical diagnoses, and the model is NOT clinically validated.

## Windows + VS Code setup
1. Install Python 3.11+, Node.js LTS, MySQL 8, VS Code, Git.
2. Open the folder in VS Code, then a terminal (PowerShell):
```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
(If activation is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)
3. Edit `.env`: set strong SECRET_KEY / JWT_SECRET_KEY and your MySQL password.
4. Create the database (enter your MySQL root password when asked):
```
mysql -u root -p < database\schema.sql
```
5. Train the model (downloads the dataset if missing):
```
python ml\train_model.py
```
   Output: `ml/models/diabetes_pipeline.joblib` and `ml/models/metrics.json` (real metrics from your run).
6. Create tables (skip if you ran schema.sql) and sample accounts:
```
python backend\manage.py init-db
python backend\manage.py seed-demo
```
   No MySQL? Set `USE_SQLITE=true` in `.env` and skip step 4.
7. Start the API: `python backend\app.py` then open http://localhost:5000/api/health
8. Run the access-control tests: `cd backend` then `python -m pytest -q`

Sample logins (SAMPLE data, password `Demo@12345`): admin@demo.local, doctor1@demo.local, doctor2@demo.local,
patient1@demo.local, patient2@demo.local, patient3@demo.local (unassigned). Remove before any real use.

## Run the website (React frontend)
Open a SECOND terminal (keep Flask running in the first):
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and click a demo account (admin / doctor / patient), then Sign in.
The frontend calls `/api/...`, which Vite forwards to Flask on port 5000 (see `frontend/vite.config.js`), so no secrets or CORS setup are needed in the browser code.

Try this flow: sign in as patient1 and run a Risk check, then sign out and sign in as doctor1: open the patient's record, publish a diet plan and schedule an appointment, then sign in as patient1 again to see them. Sign in as admin to approve users and change assignments.

## QR-code review reports
- Doctor: Appointments -> **Review report + QR** on a visit. This marks the visit completed and saves a point-in-time report (latest measurements and risk estimate, diet plan, follow-up instructions, your summary).
- Each report has a QR code and a downloadable PDF. The QR holds only a random ID, never patient data. Scanning it needs a login as that patient or their *currently assigned* doctor; anyone else gets "not found". Every scan or denied attempt is in the audit log.
- Patient: **Review reports** -> open one -> optional **Temporary share link** (1 h / 24 h / 3 days). It shows a short limited summary without login, is stored only as a hash, can be revoked, and is rate-limited.
- To scan with a phone on the same Wi-Fi: set `FRONTEND_BASE_URL=http://<your-PC-LAN-IP>:5173` in `.env`, run `npm run dev -- --host`, and allow port 5173 in Windows Firewall.
- **If you used an earlier version:** the reports tables changed. Delete `diabetes_demo.db` (SQLite) or drop and recreate the MySQL database, then run `schema.sql`/`init-db` and `seed-demo` again.

## Languages (English, Hindi, Kannada)
Use the language selector on the login page or in the sidebar. The choice is saved to your account (`users.preferred_language`) and remembered next time. Translations live in `frontend/src/locales/hi.js` and `kn.js` (English text is the key, so adding a language is one new file plus one line in `i18n.jsx`).
- Translated: login, navigation, all patient pages, risk result and disclaimer, review-report list, voice assistant.
- Not translated: doctor and admin page contents (menus are translated), and anything a doctor writes (diet plans, notes). Doctor text is shown exactly as written because machine translation could change medical instructions.
- **Have a fluent speaker check the Hindi and Kannada text, especially the "not a medical diagnosis" disclaimer, before any real demo.**

## Voice assistant (mic button, bottom-right)
Uses the browser's built-in speech features (no paid service). Works best in Chrome or Edge; other browsers can still type commands in the box.
- Say or type: "open appointments", "glucose 120 and age 50" (on the Risk check page), "read this page", "stop", "help".
- It only opens pages, fills the risk form and reads the page aloud. It never submits the form (you check the values and press the button) and gives no medical advice.
- Numbers spoken as words work in English ("one hundred twenty"); in Hindi and Kannada, digits work best. Recognition quality depends on the browser and language.
- In Chrome, speech recognition sends your audio to Google's servers. The app shows a privacy notice before the mic is first used. Typed commands send nothing.

## Troubleshooting (Windows PowerShell)
- Re-activate the virtual environment in a new terminal: `.\venv\Scripts\Activate.ps1` (adjust the path if `venv` is one folder above: `..\venv\Scripts\Activate.ps1`). If scripts are blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` first, as its own command.
- Paths with spaces need quotes: `cd "C:\Users\Your Name\Downloads\diabetes-risk-app"`.
- Do not run `python -m venv venv` again while the environment is active.

## API summary (JSON; send `Authorization: Bearer <token>`)
- POST /api/auth/register, /api/auth/login; GET/PUT /api/auth/me
- Patient: GET/PUT /api/patient/profile; POST /api/patient/predict; GET /api/patient/predictions|measurements|diet-plans|appointments|notes; GET/POST /api/patient/logs
- Doctor: GET /api/doctor/patients, /patients/<id>; POST /patients/<id>/diet-plans|notes|appointments; PUT /patients/<id>/diet-plans/<plan>, /api/doctor/appointments/<id>
- Reports: POST /api/doctor/appointments/<id>/report; GET /api/reports/<id>|/scan/<public_id>|/<id>/pdf; GET /api/patient/reports; POST|GET|DELETE /api/patient/reports/<id>/share; GET /api/shared/<token> (public)
- Admin: GET /api/admin/users|assignments|stats|audit-logs|system-status|models; PUT /users/<id>/status; POST /assignments; PUT /models/<id>/activate


## Dataset
Pima Indians Diabetes Database (NIDDK), 768 rows, 8 features. Copy mirrored at
https://github.com/jbrownlee/Datasets (original: UCI / Kaggle). If auto-download fails, save the
CSV (no header) as `ml/data/pima-indians-diabetes.csv`.

Limitations: only adult women of Pima heritage; small sample; zeros in glucose, blood pressure,
skin thickness, insulin and BMI are really missing values (treated as NaN and median-imputed
inside the pipeline); skin thickness and insulin are ~30-50% missing.

## Layout
backend/ Flask API | ml/ training, features.py, predict.py | database/schema.sql | frontend/ (Phase 4)
