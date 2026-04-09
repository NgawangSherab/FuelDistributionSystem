# NFDMS MVP

This repository contains a working MVP implementation of the National Fuel Distribution Management System described in `NFDMS_Software_Requirements_Specification_v2.docx` / `NFDMS_SRS.md`.

## Stack

- Frontend: React 19 + Vite
- Backend: FastAPI on Python
- Database: PostgreSQL 18

## Implemented SRS flows

- Public vehicle registration with Unique Vehicle ID generation using `VehicleTypeIdentifier + RegistrationNoWithoutHyphens`
- Signed QR payload generation and QR image rendering
- Public quota lookup and refueling history view
- Public dispute submission for suspected misuse
- Role-based login for Super Admin, Company Admin, Depot Distributor, and Monitoring User
- Password reset-on-first-login and optional TOTP MFA setup for admin-style roles
- Super Admin master-table CRUD for vehicle types and quota values
- Super Admin core settings management for quota cycle and misuse thresholds
- Company Admin and Super Admin user creation
- Bulk distributor import through Excel `.xlsx` upload and validation
- Distributor QR validation and refueling transaction processing
- Quota deduction, over-quota blocking, zero-quota blocking, depot reserve deduction
- Monitoring dashboard for recent distribution metrics, low reserve depots, flags, and disputes
- Super Admin vehicle blocking from the monitoring flag queue

## Project structure

- `frontend/`: React app
- `backend/`: FastAPI app
- `backend/sql/001_schema.sql`: PostgreSQL schema
- `backend/sql/002_seed.sql`: seed data for companies, depots, and vehicle types
- `Dockerfile`: unified app image that builds React and serves it from FastAPI
- `docker-compose.yml`: full deployment for the app plus PostgreSQL

## Container deployment

1. Copy `.env.example` to `.env` if you want to override secrets or the default password.
2. Build and start the full system:

```bash
docker compose up --build -d
```

3. Open the app on your laptop:

```text
http://localhost:8000
```

The React frontend is built into the Docker image and served by FastAPI, so the browser and API share the same origin. That avoids the `localhost` problem when testing from another device.

## Mobile access on your local network

1. Make sure your phone is on the same Wi‑Fi network as the laptop running Docker.
2. Find the laptop’s LAN IP address. On macOS:

```bash
ipconfig getifaddr en0
```

If you are on Ethernet, try:

```bash
ipconfig getifaddr en1
```

3. Open this URL on your phone:

```text
http://YOUR_LAPTOP_IP:8000
```

Example:

```text
http://192.168.1.25:8000
```

The distributor module will work from the phone at that address because the container listens on `0.0.0.0:8000` and the frontend uses same-origin API calls.

If the page does not open from your phone, the usual cause is the laptop firewall blocking inbound port `8000`.

## Local setup

1. Copy `.env.example` to `.env` and adjust secrets if needed.
2. Start PostgreSQL:

```bash
docker compose up -d postgres
```

3. Start the backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

4. Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

## Seeded demo accounts

These users are created automatically on backend startup if they do not already exist:

- `superadmin`
- `bnfc_admin`
- `thimphu_operator`
- `monitor1`

They all start with the password defined by `DEFAULT_INITIAL_PASSWORD` in the backend environment and are forced to change it on first login.

## Notes

- The app auto-applies the SQL schema and seed data on backend startup, so Docker-based initialization is convenient but not strictly required.
- The implementation focuses on the SRS high-priority workflows first. Lower-priority items such as offline mode, PDF exports, and predictive forecasting are not completed in this MVP.
