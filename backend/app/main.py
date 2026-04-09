from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import re
import secrets
import struct
import time
from datetime import date, datetime, timedelta, timezone
from math import atan2, cos, radians, sin, sqrt
from pathlib import Path
from typing import Any, Iterable
from uuid import UUID

import jwt
import psycopg
import qrcode
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook, load_workbook
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from psycopg.rows import dict_row
from psycopg.types.json import Json


BASE_DIR = Path(__file__).resolve().parents[1]
SQL_DIR = BASE_DIR / "sql"
FRONTEND_DIST_DIR = BASE_DIR.parent / "frontend" / "dist"
UTC = timezone.utc
PASSWORD_CONTEXT = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)
PASSWORD_PATTERN = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z\d]).{12,}$"
)
TOTP_STEP_SECONDS = 30
TOTP_DIGITS = 6


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    database_url: str = "postgresql://nfdms:nfdms_dev_password@localhost:5432/nfdms"
    jwt_secret: str = "change-me-for-production"
    qr_secret: str = "change-me-for-production"
    default_initial_password: str = "NFDMS@2026!"
    frontend_origin: str = "http://localhost:5173"
    public_base_url: str = "http://localhost:8000"
    access_token_minutes: int = 480


settings = Settings()

app = FastAPI(
    title="National Fuel Distribution Management System",
    version="2.0.0",
    summary="FastAPI backend for the National Fuel Distribution Management System.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, settings.public_base_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")


class LoginRequest(BaseModel):
    username: str
    password: str
    otp_code: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class MfaConfirmRequest(BaseModel):
    secret: str
    otp_code: str


class VehicleRegistrationRequest(BaseModel):
    registration_no: str
    vehicle_type_id: UUID
    owner_cid: str
    mobile_number: str
    chassis_no: str | None = None
    fuel_type: str


class VehicleLookupRequest(BaseModel):
    registration_no: str
    vehicle_type_id: UUID
    owner_cid: str


class DisputeCreateRequest(BaseModel):
    unique_vehicle_id: str
    owner_cid: str
    description: str = Field(min_length=10, max_length=1000)


class ScanRequest(BaseModel):
    qr_raw: str


class RefuelRequest(BaseModel):
    qr_raw: str
    litres_dispensed: float = Field(gt=0)


class VehicleTypeUpsertRequest(BaseModel):
    name: str
    identifier: str = Field(min_length=2, max_length=4)
    fuel_type: str
    quota_litres: float = Field(ge=0)
    is_active: bool = True


class UserCreateRequest(BaseModel):
    username: str
    full_name: str
    citizen_id: str
    mobile_number: str
    email: EmailStr
    role: str
    depot_code: str | None = None
    company_registration_no: str | None = None


class SettingsUpdateRequest(BaseModel):
    quota_cycle_days: int | None = Field(default=None, ge=1, le=30)
    quota_anchor_date: date | None = None
    anomaly_window_minutes: int | None = Field(default=None, ge=1, le=1440)
    anomaly_distance_km: int | None = Field(default=None, ge=1, le=500)
    abnormal_frequency_threshold: int | None = Field(default=None, ge=1, le=20)
    default_initial_password: str | None = None


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


def to_float(value: Any) -> float:
    if value is None:
        return 0.0
    return float(value)


def jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [jsonable(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "as_tuple"):  # Decimal
        return float(value)
    return value


def normalise_registration_no(registration_no: str) -> str:
    return re.sub(r"\s+", "", registration_no.strip().upper())


def registration_without_hyphens(registration_no: str) -> str:
    return normalise_registration_no(registration_no).replace("-", "")


def compute_unique_vehicle_id(vehicle_type_identifier: str, registration_no: str) -> str:
    return f"{vehicle_type_identifier.upper()}{registration_without_hyphens(registration_no)}"


def qr_sign(payload: dict[str, Any]) -> str:
    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload_json).decode("utf-8").rstrip("=")
    signature = hmac.new(settings.qr_secret.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def qr_decode(qr_raw: str) -> dict[str, Any]:
    try:
        encoded, signature = qr_raw.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed QR payload.") from exc

    expected = hmac.new(settings.qr_secret.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=400, detail="QR signature validation failed.")

    padded = encoded + "=" * (-len(encoded) % 4)
    payload = base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8")
    return json.loads(payload)


def generate_qr_data_uri(content: str) -> str:
    image = qrcode.make(content)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{encoded}"


def password_is_valid(password: str) -> bool:
    return bool(PASSWORD_PATTERN.match(password))


def hash_password(password: str) -> str:
    return PASSWORD_CONTEXT.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return PASSWORD_CONTEXT.verify(password, password_hash)


def create_access_token(user: dict[str, Any]) -> str:
    payload = {
        "sub": str(user["id"]),
        "role": user["role"],
        "exp": utcnow() + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token.") from exc


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("utf-8").rstrip("=")


def _totp_digest(secret: str, for_time: int) -> str:
    padding = "=" * (-len(secret) % 8)
    key = base64.b32decode((secret + padding).encode("utf-8"), casefold=True)
    counter = struct.pack(">Q", for_time // TOTP_STEP_SECONDS)
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**TOTP_DIGITS)).zfill(TOTP_DIGITS)


def verify_totp(secret: str, otp_code: str) -> bool:
    now = int(time.time())
    for offset in (-TOTP_STEP_SECONDS, 0, TOTP_STEP_SECONDS):
        if hmac.compare_digest(_totp_digest(secret, now + offset), otp_code):
            return True
    return False


def build_otpauth_uri(username: str, secret: str) -> str:
    return f"otpauth://totp/NFDMS:{username}?secret={secret}&issuer=NFDMS"


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius_km = 6371
    d_lat = radians(lat2 - lat1)
    d_lng = radians(lng2 - lng1)
    a = (
        sin(d_lat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lng / 2) ** 2
    )
    return 2 * radius_km * atan2(sqrt(a), sqrt(1 - a))


def db_connection() -> psycopg.Connection[Any]:
    return psycopg.connect(settings.database_url, row_factory=dict_row, autocommit=False)


def get_db() -> Iterable[psycopg.Connection[Any]]:
    with db_connection() as conn:
        yield conn


def run_sql_file(conn: psycopg.Connection[Any], filename: str) -> None:
    sql = (SQL_DIR / filename).read_text(encoding="utf-8")
    conn.execute(sql)


def set_setting(conn: psycopg.Connection[Any], key: str, value: Any) -> None:
    conn.execute(
        """
        INSERT INTO system_settings (key, value_json, updated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (key)
        DO UPDATE SET value_json = EXCLUDED.value_json, updated_at = NOW()
        """,
        (key, Json(value)),
    )


def ensure_setting(conn: psycopg.Connection[Any], key: str, value: Any) -> None:
    exists = conn.execute("SELECT key FROM system_settings WHERE key = %s", (key,)).fetchone()
    if not exists:
        set_setting(conn, key, value)


def get_setting(conn: psycopg.Connection[Any], key: str, default: Any = None) -> Any:
    row = conn.execute(
        "SELECT value_json FROM system_settings WHERE key = %s",
        (key,),
    ).fetchone()
    if not row:
        return default
    return row["value_json"]


def log_action(
    conn: psycopg.Connection[Any],
    user_id: UUID | str | None,
    action: str,
    entity: str,
    entity_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (user_id, action, entity, entity_id, details_json)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, action, entity, entity_id, Json(details or {})),
    )


def quota_period(conn: psycopg.Connection[Any]) -> tuple[date, date]:
    cycle_days = int(get_setting(conn, "quota_cycle_days", 7))
    anchor_value = get_setting(conn, "quota_anchor_date", "2026-01-01")
    anchor = date.fromisoformat(anchor_value)
    today = utcnow().date()
    days_since_anchor = max((today - anchor).days, 0)
    offset = days_since_anchor % cycle_days
    start = today - timedelta(days=offset)
    end = start + timedelta(days=cycle_days)
    return start, end


def fetch_vehicle_type(conn: psycopg.Connection[Any], vehicle_type_id: UUID | str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM vehicle_types WHERE id = %s",
        (vehicle_type_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Vehicle type not found.")
    return row


def fetch_vehicle_by_identity(
    conn: psycopg.Connection[Any],
    registration_no: str,
    vehicle_type_id: UUID | str,
    owner_cid: str,
) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT v.*, vt.name AS vehicle_type_name, vt.identifier AS vehicle_type_identifier, vt.quota_litres
        FROM vehicles v
        JOIN vehicle_types vt ON vt.id = v.vehicle_type_id
        WHERE v.registration_no = %s AND v.vehicle_type_id = %s AND v.owner_cid = %s
        """,
        (normalise_registration_no(registration_no), vehicle_type_id, owner_cid.strip()),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Vehicle not found for the supplied identity.")
    return row


def current_override(conn: psycopg.Connection[Any], unique_vehicle_id: str) -> float:
    row = conn.execute(
        """
        SELECT COALESCE(SUM(litres), 0) AS litres
        FROM vehicle_quota_overrides
        WHERE unique_vehicle_id = %s
          AND (expires_at IS NULL OR expires_at >= NOW())
        """,
        (unique_vehicle_id,),
    ).fetchone()
    return to_float(row["litres"]) if row else 0.0


def ensure_quota_balance(conn: psycopg.Connection[Any], unique_vehicle_id: str) -> dict[str, Any]:
    start, end = quota_period(conn)
    existing = conn.execute(
        """
        SELECT qb.*
        FROM quota_balances qb
        WHERE qb.unique_vehicle_id = %s
          AND qb.period_start = %s
          AND qb.period_end = %s
        FOR UPDATE
        """,
        (unique_vehicle_id, start, end),
    ).fetchone()
    if existing:
        return existing

    vehicle = conn.execute(
        """
        SELECT v.unique_vehicle_id, vt.quota_litres
        FROM vehicles v
        JOIN vehicle_types vt ON vt.id = v.vehicle_type_id
        WHERE v.unique_vehicle_id = %s
        """,
        (unique_vehicle_id,),
    ).fetchone()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")

    override_litres = current_override(conn, unique_vehicle_id)
    allocated = max(to_float(vehicle["quota_litres"]) + override_litres, 0)

    balance = conn.execute(
        """
        INSERT INTO quota_balances (
          unique_vehicle_id, period_start, period_end, quota_allocated, quota_remaining, override_litres
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (unique_vehicle_id, start, end, allocated, allocated, override_litres),
    ).fetchone()
    return balance


def flag_vehicle(
    conn: psycopg.Connection[Any],
    unique_vehicle_id: str,
    flag_type: str,
    severity: str,
    description: str,
    transaction_id: UUID | str | None = None,
) -> dict[str, Any]:
    flag = conn.execute(
        """
        INSERT INTO flag_incidents (unique_vehicle_id, transaction_id, flag_type, severity, description)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
        """,
        (unique_vehicle_id, transaction_id, flag_type, severity, description),
    ).fetchone()
    log_action(
        conn,
        None,
        "FLAG_CREATED",
        "flag_incident",
        str(flag["id"]),
        {"vehicle_id": unique_vehicle_id, "flag_type": flag_type, "severity": severity},
    )
    return flag


def check_role(user: dict[str, Any], allowed_roles: set[str]) -> None:
    if user["role"] not in allowed_roles:
        raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")


def get_current_user(
    authorization: str | None = Header(default=None),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required.")
    token = authorization.split(" ", 1)[1]
    payload = decode_access_token(token)
    user = conn.execute(
        "SELECT * FROM users WHERE id = %s AND is_active = TRUE",
        (payload["sub"],),
    ).fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="User session is no longer valid.")
    return user


def user_scope_clause(user: dict[str, Any]) -> tuple[str, list[Any]]:
    if user["role"] == "super_admin" or user["role"] == "monitoring_user":
        return "", []
    if user["role"] == "company_admin":
        return "WHERE d.company_id = %s", [user["company_id"]]
    return "WHERE d.id = %s", [user["depot_id"]]


def serialise_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(user["id"]),
        "username": user["username"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "company_id": str(user["company_id"]) if user["company_id"] else None,
        "depot_id": str(user["depot_id"]) if user["depot_id"] else None,
        "force_password_change": user["force_password_change"],
        "mfa_enabled": user["mfa_enabled"],
    }


def bootstrap_defaults() -> None:
    with db_connection() as conn:
        run_sql_file(conn, "001_schema.sql")
        run_sql_file(conn, "002_seed.sql")
        conn.execute("ALTER TABLE vehicles ALTER COLUMN chassis_no DROP NOT NULL")

        ensure_setting(conn, "quota_cycle_days", 7)
        ensure_setting(conn, "quota_anchor_date", "2026-01-01")
        ensure_setting(conn, "anomaly_window_minutes", 180)
        ensure_setting(conn, "anomaly_distance_km", 80)
        ensure_setting(conn, "abnormal_frequency_threshold", 3)
        ensure_setting(conn, "distribution_mode", "Manual")
        ensure_setting(conn, "default_initial_password_hash", hash_password(settings.default_initial_password))

        company = conn.execute(
            "SELECT id FROM companies WHERE registration_no = 'BNFC-001'"
        ).fetchone()
        depot = conn.execute("SELECT id FROM depots WHERE code = 'THI-01'").fetchone()

        default_password_hash = get_setting(conn, "default_initial_password_hash")
        users_to_seed = [
            {
                "username": "superadmin",
                "full_name": "NFDMS Super Admin",
                "citizen_id": "11111111111",
                "mobile_number": "17111111",
                "email": "superadmin@nfdms.bt",
                "role": "super_admin",
                "company_id": None,
                "depot_id": None,
            },
            {
                "username": "monitor1",
                "full_name": "Monitoring Officer",
                "citizen_id": "22222222222",
                "mobile_number": "17222222",
                "email": "monitor@nfdms.bt",
                "role": "monitoring_user",
                "company_id": None,
                "depot_id": None,
            },
            {
                "username": "bnfc_admin",
                "full_name": "BNFC Company Admin",
                "citizen_id": "33333333333",
                "mobile_number": "17333333",
                "email": "admin@bnfc.bt",
                "role": "company_admin",
                "company_id": company["id"] if company else None,
                "depot_id": None,
            },
            {
                "username": "thimphu_operator",
                "full_name": "Thimphu Depot Operator",
                "citizen_id": "44444444444",
                "mobile_number": "17444444",
                "email": "operator@bnfc.bt",
                "role": "depot_distributor",
                "company_id": company["id"] if company else None,
                "depot_id": depot["id"] if depot else None,
            },
        ]

        for seed_user in users_to_seed:
            exists = conn.execute(
                "SELECT id FROM users WHERE username = %s",
                (seed_user["username"],),
            ).fetchone()
            if exists:
                continue
            conn.execute(
                """
                INSERT INTO users (
                  username, full_name, citizen_id, mobile_number, email, role, password_hash,
                  company_id, depot_id, force_password_change
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                """,
                (
                    seed_user["username"],
                    seed_user["full_name"],
                    seed_user["citizen_id"],
                    seed_user["mobile_number"],
                    seed_user["email"],
                    seed_user["role"],
                    default_password_hash,
                    seed_user["company_id"],
                    seed_user["depot_id"],
                ),
            )

        conn.commit()


@app.on_event("startup")
def on_startup() -> None:
    bootstrap_defaults()


@app.get("/api/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "service": "nfdms-backend"}


@app.get("/api/public/vehicle-types")
def list_vehicle_types(conn: psycopg.Connection[Any] = Depends(get_db)) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, name, identifier, fuel_type, quota_litres, is_active
        FROM vehicle_types
        WHERE is_active = TRUE
        ORDER BY name
        """
    ).fetchall()
    return [jsonable(row) for row in rows]


@app.post("/api/public/register-vehicle")
def register_vehicle(
    request: VehicleRegistrationRequest,
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    vehicle_type = fetch_vehicle_type(conn, request.vehicle_type_id)
    unique_vehicle_id = compute_unique_vehicle_id(vehicle_type["identifier"], request.registration_no)

    existing = conn.execute(
        "SELECT current_qr_version FROM vehicles WHERE unique_vehicle_id = %s",
        (unique_vehicle_id,),
    ).fetchone()
    version = int(existing["current_qr_version"]) + 1 if existing else 1
    qr_token = secrets.token_urlsafe(18)

    payload = {
        "unique_vehicle_id": unique_vehicle_id,
        "registration_no": normalise_registration_no(request.registration_no),
        "vehicle_type_id": str(vehicle_type["id"]),
        "vehicle_type": vehicle_type["name"],
        "vehicle_type_identifier": vehicle_type["identifier"],
        "owner_cid": request.owner_cid.strip(),
        "fuel_type": request.fuel_type,
        "qr_token": qr_token,
        "version": version,
        "issued_at": utcnow().isoformat(),
    }
    qr_raw = qr_sign(payload)
    qr_image = generate_qr_data_uri(qr_raw)

    conn.execute(
        """
        INSERT INTO vehicles (
          unique_vehicle_id, registration_no, vehicle_type_id, owner_cid, mobile_number,
          chassis_no, fuel_type, current_qr_version, current_qr_token, qr_payload
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (unique_vehicle_id)
        DO UPDATE SET
          registration_no = EXCLUDED.registration_no,
          vehicle_type_id = EXCLUDED.vehicle_type_id,
          owner_cid = EXCLUDED.owner_cid,
          mobile_number = EXCLUDED.mobile_number,
          chassis_no = EXCLUDED.chassis_no,
          fuel_type = EXCLUDED.fuel_type,
          current_qr_version = EXCLUDED.current_qr_version,
          current_qr_token = EXCLUDED.current_qr_token,
          qr_payload = EXCLUDED.qr_payload,
          status = 'ACTIVE',
          updated_at = NOW()
        """,
        (
            unique_vehicle_id,
            normalise_registration_no(request.registration_no),
            request.vehicle_type_id,
            request.owner_cid.strip(),
            request.mobile_number.strip(),
            request.chassis_no.strip() if request.chassis_no else None,
            request.fuel_type.strip(),
            version,
            qr_token,
            Json(payload),
        ),
    )
    balance = ensure_quota_balance(conn, unique_vehicle_id)
    log_action(
        conn,
        None,
        "QR_GENERATED",
        "vehicle",
        unique_vehicle_id,
        {"version": version, "vehicle_type": vehicle_type["name"]},
    )
    conn.commit()

    return {
        "vehicle": {
            "unique_vehicle_id": unique_vehicle_id,
            "registration_no": normalise_registration_no(request.registration_no),
            "vehicle_type": vehicle_type["name"],
            "fuel_type": request.fuel_type,
        },
        "quota": jsonable(balance),
        "qr_raw": qr_raw,
        "qr_image": qr_image,
    }


@app.post("/api/public/lookup-vehicle")
def lookup_vehicle(
    request: VehicleLookupRequest,
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    vehicle = fetch_vehicle_by_identity(
        conn,
        request.registration_no,
        request.vehicle_type_id,
        request.owner_cid,
    )
    balance = ensure_quota_balance(conn, vehicle["unique_vehicle_id"])
    history = conn.execute(
        """
        SELECT t.id, t.litres_dispensed, t.remaining_after, t.occurred_at,
               d.name AS depot_name, d.district, d.code AS depot_code
        FROM fuel_transactions t
        JOIN depots d ON d.id = t.depot_id
        WHERE t.unique_vehicle_id = %s
        ORDER BY t.occurred_at DESC
        LIMIT 20
        """,
        (vehicle["unique_vehicle_id"],),
    ).fetchall()
    flags = conn.execute(
        """
        SELECT id, flag_type, severity, description, status, created_at
        FROM flag_incidents
        WHERE unique_vehicle_id = %s
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (vehicle["unique_vehicle_id"],),
    ).fetchall()
    conn.commit()
    return {
        "vehicle": jsonable(vehicle),
        "quota": jsonable(balance),
        "history": [jsonable(row) for row in history],
        "flags": [jsonable(row) for row in flags],
    }


@app.post("/api/public/disputes", status_code=status.HTTP_201_CREATED)
def create_dispute(
    request: DisputeCreateRequest,
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    vehicle = conn.execute(
        "SELECT unique_vehicle_id, owner_cid FROM vehicles WHERE unique_vehicle_id = %s",
        (request.unique_vehicle_id,),
    ).fetchone()
    if not vehicle or vehicle["owner_cid"] != request.owner_cid.strip():
        raise HTTPException(status_code=404, detail="Vehicle not found for the supplied owner identity.")
    dispute = conn.execute(
        """
        INSERT INTO disputes (unique_vehicle_id, owner_cid, description)
        VALUES (%s, %s, %s)
        RETURNING *
        """,
        (request.unique_vehicle_id, request.owner_cid.strip(), request.description.strip()),
    ).fetchone()
    log_action(
        conn,
        None,
        "DISPUTE_CREATED",
        "dispute",
        str(dispute["id"]),
        {"vehicle_id": request.unique_vehicle_id},
    )
    conn.commit()
    return jsonable(dispute)


@app.post("/api/auth/login")
def login(
    request: LoginRequest,
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    user = conn.execute(
        "SELECT * FROM users WHERE username = %s",
        (request.username.strip().lower(),),
    ).fetchone()
    if not user or not user["is_active"]:
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if user["locked_until"] and user["locked_until"] > utcnow():
        raise HTTPException(status_code=423, detail="Account is locked. Try again later.")

    if not verify_password(request.password, user["password_hash"]):
        attempts = int(user["failed_login_attempts"]) + 1
        locked_until = utcnow() + timedelta(minutes=15) if attempts >= 5 else None
        conn.execute(
            """
            UPDATE users
            SET failed_login_attempts = %s, locked_until = %s, updated_at = NOW()
            WHERE id = %s
            """,
            (attempts, locked_until, user["id"]),
        )
        conn.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if user["mfa_enabled"]:
        if not request.otp_code or not verify_totp(user["mfa_secret"], request.otp_code):
            raise HTTPException(status_code=401, detail="A valid MFA code is required.")

    conn.execute(
        """
        UPDATE users
        SET failed_login_attempts = 0, locked_until = NULL, updated_at = NOW()
        WHERE id = %s
        """,
        (user["id"],),
    )
    log_action(conn, user["id"], "LOGIN_SUCCESS", "user", str(user["id"]), {})
    conn.commit()
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": serialise_user(user),
    }


@app.get("/api/auth/me")
def current_profile(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return serialise_user(user)


@app.post("/api/auth/change-password")
def change_password(
    request: ChangePasswordRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, str]:
    if not verify_password(request.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if not password_is_valid(request.new_password):
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 12 characters and include upper, lower, digit, and symbol.",
        )
    if request.new_password == request.current_password:
        raise HTTPException(status_code=400, detail="The new password must differ from the current password.")

    conn.execute(
        """
        UPDATE users
        SET password_hash = %s, force_password_change = FALSE, updated_at = NOW()
        WHERE id = %s
        """,
        (hash_password(request.new_password), user["id"]),
    )
    log_action(conn, user["id"], "PASSWORD_CHANGED", "user", str(user["id"]), {})
    conn.commit()
    return {"message": "Password updated successfully."}


@app.post("/api/auth/mfa/setup")
def mfa_setup(
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    check_role(user, {"super_admin", "company_admin", "monitoring_user"})
    secret = generate_totp_secret()
    return {
        "secret": secret,
        "otpauth_uri": build_otpauth_uri(user["username"], secret),
    }


@app.post("/api/auth/mfa/confirm")
def mfa_confirm(
    request: MfaConfirmRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, str]:
    check_role(user, {"super_admin", "company_admin", "monitoring_user"})
    if not verify_totp(request.secret, request.otp_code):
        raise HTTPException(status_code=400, detail="Invalid MFA code.")
    conn.execute(
        """
        UPDATE users
        SET mfa_enabled = TRUE, mfa_secret = %s, updated_at = NOW()
        WHERE id = %s
        """,
        (request.secret, user["id"]),
    )
    log_action(conn, user["id"], "MFA_ENABLED", "user", str(user["id"]), {})
    conn.commit()
    return {"message": "Multi-factor authentication enabled."}


@app.get("/api/admin/reference-data")
def reference_data(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin", "company_admin"})
    depots_query = """
        SELECT d.id, d.code, d.name, d.district, d.company_id, c.registration_no AS company_registration_no
        FROM depots d
        JOIN companies c ON c.id = d.company_id
        ORDER BY d.name
    """
    params: list[Any] = []
    if user["role"] == "company_admin":
        depots_query = """
            SELECT d.id, d.code, d.name, d.district, d.company_id, c.registration_no AS company_registration_no
            FROM depots d
            JOIN companies c ON c.id = d.company_id
            WHERE d.company_id = %s
            ORDER BY d.name
        """
        params.append(user["company_id"])

    depots = conn.execute(depots_query, params).fetchall()
    companies_query = "SELECT id, name, registration_no FROM companies ORDER BY name"
    if user["role"] == "company_admin":
        companies_query = "SELECT id, name, registration_no FROM companies WHERE id = %s"
        companies = conn.execute(companies_query, (user["company_id"],)).fetchall()
    else:
        companies = conn.execute(companies_query).fetchall()
    return {
        "depots": [jsonable(row) for row in depots],
        "companies": [jsonable(row) for row in companies],
    }


@app.get("/api/admin/master-table")
def admin_master_table(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> list[dict[str, Any]]:
    check_role(user, {"super_admin"})
    rows = conn.execute(
        """
        SELECT id, name, identifier, fuel_type, quota_litres, is_active, updated_at
        FROM vehicle_types
        ORDER BY name
        """
    ).fetchall()
    return [jsonable(row) for row in rows]


@app.post("/api/admin/master-table", status_code=status.HTTP_201_CREATED)
def create_vehicle_type(
    request: VehicleTypeUpsertRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin"})
    row = conn.execute(
        """
        INSERT INTO vehicle_types (name, identifier, fuel_type, quota_litres, is_active)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            request.name.strip(),
            request.identifier.strip().upper(),
            request.fuel_type.strip(),
            request.quota_litres,
            request.is_active,
        ),
    ).fetchone()
    log_action(conn, user["id"], "VEHICLE_TYPE_CREATED", "vehicle_type", str(row["id"]), jsonable(row))
    conn.commit()
    return jsonable(row)


@app.put("/api/admin/master-table/{vehicle_type_id}")
def update_vehicle_type(
    vehicle_type_id: UUID,
    request: VehicleTypeUpsertRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin"})
    row = conn.execute(
        """
        UPDATE vehicle_types
        SET name = %s,
            identifier = %s,
            fuel_type = %s,
            quota_litres = %s,
            is_active = %s,
            updated_at = NOW()
        WHERE id = %s
        RETURNING *
        """,
        (
            request.name.strip(),
            request.identifier.strip().upper(),
            request.fuel_type.strip(),
            request.quota_litres,
            request.is_active,
            vehicle_type_id,
        ),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Vehicle type not found.")
    log_action(conn, user["id"], "VEHICLE_TYPE_UPDATED", "vehicle_type", str(vehicle_type_id), jsonable(row))
    conn.commit()
    return jsonable(row)


@app.get("/api/admin/settings")
def admin_settings(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin"})
    return {
        "quota_cycle_days": get_setting(conn, "quota_cycle_days", 7),
        "quota_anchor_date": get_setting(conn, "quota_anchor_date", "2026-01-01"),
        "anomaly_window_minutes": get_setting(conn, "anomaly_window_minutes", 180),
        "anomaly_distance_km": get_setting(conn, "anomaly_distance_km", 80),
        "abnormal_frequency_threshold": get_setting(conn, "abnormal_frequency_threshold", 3),
        "distribution_mode": get_setting(conn, "distribution_mode", "Manual"),
    }


@app.put("/api/admin/settings")
def update_settings(
    request: SettingsUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin"})

    payload = request.model_dump(exclude_none=True)
    if request.default_initial_password is not None:
        if not password_is_valid(request.default_initial_password):
            raise HTTPException(
                status_code=400,
                detail="Default password must satisfy the same complexity rules as user passwords.",
            )
        set_setting(conn, "default_initial_password_hash", hash_password(request.default_initial_password))
        payload.pop("default_initial_password", None)

    for key, value in payload.items():
        set_setting(conn, key, value.isoformat() if isinstance(value, date) else value)

    log_action(conn, user["id"], "SETTINGS_UPDATED", "system_settings", "core", payload)
    conn.commit()
    return admin_settings(user, conn)


@app.get("/api/admin/users")
def list_users(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> list[dict[str, Any]]:
    check_role(user, {"super_admin", "company_admin"})
    params: list[Any] = []
    query = """
        SELECT u.id, u.username, u.full_name, u.email, u.role, u.is_active, u.force_password_change,
               c.name AS company_name, d.code AS depot_code, d.name AS depot_name
        FROM users u
        LEFT JOIN companies c ON c.id = u.company_id
        LEFT JOIN depots d ON d.id = u.depot_id
    """
    if user["role"] == "company_admin":
        query += " WHERE u.company_id = %s"
        params.append(user["company_id"])
    query += " ORDER BY u.created_at DESC"
    rows = conn.execute(query, params).fetchall()
    return [jsonable(row) for row in rows]


def prepare_user_insert(
    conn: psycopg.Connection[Any],
    operator: dict[str, Any],
    payload: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    role = payload["role"]
    allowed_roles = {"company_admin", "depot_distributor", "monitoring_user"}
    if role not in allowed_roles:
        raise HTTPException(status_code=400, detail="Unsupported role.")
    if operator["role"] == "company_admin" and role != "depot_distributor":
        raise HTTPException(status_code=403, detail="Company Admin may only create depot distributor accounts.")

    company_id = None
    depot_id = None
    if role == "company_admin":
        company_registration_no = payload.get("company_registration_no")
        if not company_registration_no:
            raise HTTPException(status_code=400, detail="Company registration number is required for company admins.")
        company = conn.execute(
            "SELECT id FROM companies WHERE registration_no = %s",
            (company_registration_no,),
        ).fetchone()
        if not company:
            raise HTTPException(status_code=404, detail="Company not found.")
        company_id = company["id"]
    elif role == "depot_distributor":
        depot_code = payload.get("depot_code")
        if not depot_code:
            raise HTTPException(status_code=400, detail="Depot code is required for depot distributor accounts.")
        depot = conn.execute(
            """
            SELECT d.id, d.company_id
            FROM depots d
            WHERE d.code = %s
            """,
            (depot_code,),
        ).fetchone()
        if not depot:
            raise HTTPException(status_code=404, detail="Depot not found.")
        if operator["role"] == "company_admin" and depot["company_id"] != operator["company_id"]:
            raise HTTPException(status_code=403, detail="Depot is outside the Company Admin scope.")
        depot_id = depot["id"]
        company_id = depot["company_id"]
    elif role == "monitoring_user":
        check_role(operator, {"super_admin"})

    if operator["role"] == "company_admin":
        company_id = operator["company_id"]

    default_password_hash = get_setting(conn, "default_initial_password_hash")
    insert_payload = {
        "username": payload["username"].strip().lower(),
        "full_name": payload["full_name"].strip(),
        "citizen_id": payload["citizen_id"].strip(),
        "mobile_number": payload["mobile_number"].strip(),
        "email": payload["email"].strip().lower(),
        "role": role,
        "company_id": company_id,
        "depot_id": depot_id,
        "password_hash": default_password_hash,
    }
    return insert_payload, role


@app.post("/api/admin/users", status_code=status.HTTP_201_CREATED)
def create_user(
    request: UserCreateRequest,
    operator: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(operator, {"super_admin", "company_admin"})
    payload, _ = prepare_user_insert(conn, operator, request.model_dump())
    row = conn.execute(
        """
        INSERT INTO users (
          username, full_name, citizen_id, mobile_number, email, role, password_hash,
          company_id, depot_id, force_password_change
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
        RETURNING id, username, full_name, email, role, company_id, depot_id, force_password_change
        """,
        (
            payload["username"],
            payload["full_name"],
            payload["citizen_id"],
            payload["mobile_number"],
            payload["email"],
            payload["role"],
            payload["password_hash"],
            payload["company_id"],
            payload["depot_id"],
        ),
    ).fetchone()
    log_action(conn, operator["id"], "USER_CREATED", "user", str(row["id"]), jsonable(row))
    conn.commit()
    return jsonable(row)


def build_bulk_template() -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Distributor Import"
    headers = [
        "Username",
        "Full Name",
        "Citizen ID",
        "Mobile Number",
        "Email",
        "Depot Code",
        "Role",
        "Company Registration No",
    ]
    worksheet.append(headers)
    worksheet.append(
        [
            "paro_operator",
            "Paro Depot Operator",
            "55555555555",
            "17555555",
            "paro.operator@nfdms.bt",
            "PAR-02",
            "depot_distributor",
            "BNFC-001",
        ]
    )
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@app.get("/api/admin/bulk-template")
def bulk_template(
    user: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    check_role(user, {"super_admin", "company_admin"})
    return StreamingResponse(
        io.BytesIO(build_bulk_template()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="nfdms-distributor-template.xlsx"'},
    )


def parse_bulk_rows(file_bytes: bytes) -> list[dict[str, str]]:
    workbook = load_workbook(filename=io.BytesIO(file_bytes))
    worksheet = workbook.active
    header_cells = [cell.value for cell in worksheet[1]]
    required_headers = {
        "Username",
        "Full Name",
        "Citizen ID",
        "Mobile Number",
        "Email",
        "Depot Code",
        "Role",
        "Company Registration No",
    }
    if set(header_cells) != required_headers:
        raise HTTPException(status_code=400, detail="Uploaded workbook does not match the expected template.")

    rows: list[dict[str, str]] = []
    for index, values in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
        if not any(values):
            continue
        row = dict(zip(header_cells, values))
        rows.append(
            {
                "row_number": str(index),
                "username": str(row["Username"] or "").strip(),
                "full_name": str(row["Full Name"] or "").strip(),
                "citizen_id": str(row["Citizen ID"] or "").strip(),
                "mobile_number": str(row["Mobile Number"] or "").strip(),
                "email": str(row["Email"] or "").strip(),
                "depot_code": str(row["Depot Code"] or "").strip(),
                "role": str(row["Role"] or "").strip(),
                "company_registration_no": str(row["Company Registration No"] or "").strip(),
            }
        )
    return rows


@app.post("/api/admin/bulk-import")
def bulk_import_users(
    commit: bool = Form(default=False),
    file: UploadFile = File(...),
    operator: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(operator, {"super_admin", "company_admin"})
    rows = parse_bulk_rows(file.file.read())

    preview: list[dict[str, Any]] = []
    valid_payloads: list[dict[str, Any]] = []
    seen_usernames: set[str] = set()
    for row in rows:
        errors: list[str] = []
        for required_field in ("username", "full_name", "citizen_id", "mobile_number", "email", "role"):
            if not row[required_field]:
                errors.append(f"{required_field} is required.")
        if row["username"].lower() in seen_usernames:
            errors.append("Username is duplicated within the upload.")
        else:
            seen_usernames.add(row["username"].lower())

        try:
            payload, _ = prepare_user_insert(conn, operator, row)
        except HTTPException as exc:
            errors.append(exc.detail if isinstance(exc.detail, str) else "Validation failed.")
            payload = None

        if payload:
            duplicate = conn.execute(
                "SELECT id FROM users WHERE username = %s OR email = %s",
                (payload["username"], payload["email"]),
            ).fetchone()
            if duplicate:
                errors.append("Username or email already exists.")

        preview.append(
            {
                "row_number": row["row_number"],
                "username": row["username"],
                "status": "valid" if not errors else "invalid",
                "errors": errors,
            }
        )
        if not errors and payload:
            valid_payloads.append(payload)

    if commit and valid_payloads:
        for payload in valid_payloads:
            conn.execute(
                """
                INSERT INTO users (
                  username, full_name, citizen_id, mobile_number, email, role, password_hash,
                  company_id, depot_id, force_password_change
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                """,
                (
                    payload["username"],
                    payload["full_name"],
                    payload["citizen_id"],
                    payload["mobile_number"],
                    payload["email"],
                    payload["role"],
                    payload["password_hash"],
                    payload["company_id"],
                    payload["depot_id"],
                ),
            )
        log_action(
            conn,
            operator["id"],
            "BULK_IMPORT_USERS",
            "user",
            "bulk-import",
            {"processed": len(rows), "created": len(valid_payloads)},
        )
        conn.commit()

    return {
        "processed": len(rows),
        "created": len(valid_payloads) if commit else 0,
        "valid": len(valid_payloads),
        "invalid": len(rows) - len(valid_payloads),
        "preview": preview,
    }


@app.post("/api/distributor/scan")
def distributor_scan(
    request: ScanRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"depot_distributor", "company_admin", "super_admin"})
    payload = qr_decode(request.qr_raw)
    vehicle = conn.execute(
        """
        SELECT v.*, vt.name AS vehicle_type_name, vt.identifier AS vehicle_type_identifier, vt.quota_litres
        FROM vehicles v
        JOIN vehicle_types vt ON vt.id = v.vehicle_type_id
        WHERE v.unique_vehicle_id = %s
        """,
        (payload["unique_vehicle_id"],),
    ).fetchone()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    if vehicle["status"] != "ACTIVE":
        raise HTTPException(status_code=403, detail="Vehicle is currently blocked from refueling.")
    if payload["version"] != vehicle["current_qr_version"] or payload["qr_token"] != vehicle["current_qr_token"]:
        raise HTTPException(status_code=400, detail="QR code has been superseded or invalidated.")

    balance = ensure_quota_balance(conn, vehicle["unique_vehicle_id"])
    history = conn.execute(
        """
        SELECT occurred_at, litres_dispensed, remaining_after
        FROM fuel_transactions
        WHERE unique_vehicle_id = %s
        ORDER BY occurred_at DESC
        LIMIT 5
        """,
        (vehicle["unique_vehicle_id"],),
    ).fetchall()
    conn.commit()
    return {
        "vehicle": jsonable(vehicle),
        "quota": jsonable(balance),
        "recent_transactions": [jsonable(row) for row in history],
    }


def evaluate_post_transaction_flags(
    conn: psycopg.Connection[Any],
    unique_vehicle_id: str,
    transaction_id: UUID,
) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    current_txn = conn.execute(
        """
        SELECT t.*, d.name AS depot_name
        FROM fuel_transactions t
        JOIN depots d ON d.id = t.depot_id
        WHERE t.id = %s
        """,
        (transaction_id,),
    ).fetchone()
    if not current_txn:
        return flags

    anomaly_window_minutes = int(get_setting(conn, "anomaly_window_minutes", 180))
    anomaly_distance_km = float(get_setting(conn, "anomaly_distance_km", 80))
    prior_txn = conn.execute(
        """
        SELECT location_lat, location_lng, occurred_at
        FROM fuel_transactions
        WHERE unique_vehicle_id = %s AND id <> %s
        ORDER BY occurred_at DESC
        LIMIT 1
        """,
        (unique_vehicle_id, transaction_id),
    ).fetchone()
    if prior_txn:
        elapsed = current_txn["occurred_at"] - prior_txn["occurred_at"]
        distance = haversine_km(
            to_float(prior_txn["location_lat"]),
            to_float(prior_txn["location_lng"]),
            to_float(current_txn["location_lat"]),
            to_float(current_txn["location_lng"]),
        )
        if elapsed <= timedelta(minutes=anomaly_window_minutes) and distance >= anomaly_distance_km:
            flags.append(
                flag_vehicle(
                    conn,
                    unique_vehicle_id,
                    "geographic_anomaly",
                    "suspicious",
                    f"Vehicle refueled {distance:.1f}km apart within {int(elapsed.total_seconds() // 60)} minutes.",
                    transaction_id,
                )
            )

    abnormal_frequency_threshold = int(get_setting(conn, "abnormal_frequency_threshold", 3))
    recent_count = conn.execute(
        """
        SELECT COUNT(*) AS refuel_count
        FROM fuel_transactions
        WHERE unique_vehicle_id = %s
          AND occurred_at >= NOW() - INTERVAL '24 hours'
        """,
        (unique_vehicle_id,),
    ).fetchone()
    if recent_count and int(recent_count["refuel_count"]) > abnormal_frequency_threshold:
        flags.append(
            flag_vehicle(
                conn,
                unique_vehicle_id,
                "high_frequency_refuel",
                "warning",
                "Vehicle exceeded the configured refueling frequency threshold within 24 hours.",
                transaction_id,
            )
        )
    return flags


@app.post("/api/distributor/refuel")
def distributor_refuel(
    request: RefuelRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"depot_distributor"})
    if not user["depot_id"]:
        raise HTTPException(status_code=400, detail="Distributor user is not assigned to a depot.")

    payload = qr_decode(request.qr_raw)
    vehicle = conn.execute(
        """
        SELECT v.*, vt.name AS vehicle_type_name, vt.identifier AS vehicle_type_identifier, vt.quota_litres,
               d.gps_lat, d.gps_lng
        FROM vehicles v
        JOIN vehicle_types vt ON vt.id = v.vehicle_type_id
        JOIN depots d ON d.id = %s
        WHERE v.unique_vehicle_id = %s
        """,
        (user["depot_id"], payload["unique_vehicle_id"]),
    ).fetchone()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    if vehicle["status"] != "ACTIVE":
        raise HTTPException(status_code=403, detail="Vehicle is blocked from refueling.")
    if payload["version"] != vehicle["current_qr_version"] or payload["qr_token"] != vehicle["current_qr_token"]:
        raise HTTPException(status_code=400, detail="QR code has been superseded or invalidated.")

    balance = ensure_quota_balance(conn, vehicle["unique_vehicle_id"])
    if to_float(vehicle["quota_litres"]) == 0:
        flag = flag_vehicle(
            conn,
            vehicle["unique_vehicle_id"],
            "zero_quota_attempt",
            "blocked",
            "Vehicle type quota is configured to zero and dispensing is not allowed.",
        )
        conn.commit()
        raise HTTPException(status_code=403, detail={"message": "Vehicle type is not allowed to receive quota.", "flag": jsonable(flag)})

    if request.litres_dispensed > to_float(balance["quota_remaining"]):
        flag = flag_vehicle(
            conn,
            vehicle["unique_vehicle_id"],
            "over_quota_attempt",
            "blocked",
            "Attempted to dispense more litres than the remaining quota.",
        )
        conn.commit()
        raise HTTPException(status_code=400, detail={"message": "Dispensed litres exceed remaining quota.", "flag": jsonable(flag)})

    depot = conn.execute(
        "SELECT * FROM depots WHERE id = %s FOR UPDATE",
        (user["depot_id"],),
    ).fetchone()
    if to_float(depot["fuel_reserve_litres"]) < request.litres_dispensed:
        raise HTTPException(status_code=400, detail="Depot reserve is insufficient for the requested dispensing amount.")

    remaining_after = to_float(balance["quota_remaining"]) - request.litres_dispensed
    transaction = conn.execute(
        """
        INSERT INTO fuel_transactions (
          unique_vehicle_id, depot_id, distributor_user_id, litres_dispensed, remaining_after, location_lat, location_lng
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            vehicle["unique_vehicle_id"],
            user["depot_id"],
            user["id"],
            request.litres_dispensed,
            remaining_after,
            depot["gps_lat"],
            depot["gps_lng"],
        ),
    ).fetchone()
    conn.execute(
        """
        UPDATE quota_balances
        SET quota_used = quota_used + %s,
            quota_remaining = quota_remaining - %s,
            updated_at = NOW()
        WHERE id = %s
        """,
        (request.litres_dispensed, request.litres_dispensed, balance["id"]),
    )
    conn.execute(
        """
        UPDATE depots
        SET fuel_reserve_litres = fuel_reserve_litres - %s
        WHERE id = %s
        """,
        (request.litres_dispensed, user["depot_id"]),
    )
    log_action(
        conn,
        user["id"],
        "REFUEL_COMPLETED",
        "fuel_transaction",
        str(transaction["id"]),
        {"vehicle_id": vehicle["unique_vehicle_id"], "litres": request.litres_dispensed},
    )
    flags = evaluate_post_transaction_flags(conn, vehicle["unique_vehicle_id"], transaction["id"])
    updated_balance = conn.execute(
        "SELECT * FROM quota_balances WHERE id = %s",
        (balance["id"],),
    ).fetchone()
    conn.commit()
    return {
        "transaction": jsonable(transaction),
        "quota": jsonable(updated_balance),
        "flags": [jsonable(flag) for flag in flags],
    }


@app.get("/api/distributor/reports")
def distributor_reports(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"depot_distributor"})
    depot_id = user["depot_id"]
    daily = conn.execute(
        """
        SELECT COUNT(*) AS transaction_count,
               COALESCE(SUM(litres_dispensed), 0) AS litres_dispensed
        FROM fuel_transactions
        WHERE depot_id = %s AND occurred_at >= NOW() - INTERVAL '1 day'
        """,
        (depot_id,),
    ).fetchone()
    weekly = conn.execute(
        """
        SELECT COUNT(*) AS transaction_count,
               COALESCE(SUM(litres_dispensed), 0) AS litres_dispensed
        FROM fuel_transactions
        WHERE depot_id = %s AND occurred_at >= NOW() - INTERVAL '7 days'
        """,
        (depot_id,),
    ).fetchone()
    flags = conn.execute(
        """
        SELECT COUNT(*) AS flag_count
        FROM flag_incidents fi
        JOIN fuel_transactions ft ON ft.id = fi.transaction_id
        WHERE ft.depot_id = %s AND fi.created_at >= NOW() - INTERVAL '7 days'
        """,
        (depot_id,),
    ).fetchone()
    return {
        "daily": jsonable(daily),
        "weekly": jsonable(weekly),
        "flags_last_7_days": int(flags["flag_count"]) if flags else 0,
    }


@app.get("/api/monitoring/dashboard")
def monitoring_dashboard(
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, Any]:
    check_role(user, {"super_admin", "company_admin", "monitoring_user"})

    totals = conn.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM vehicles) AS vehicle_count,
          (SELECT COUNT(*) FROM fuel_transactions WHERE occurred_at >= NOW() - INTERVAL '7 days') AS weekly_transactions,
          (SELECT COALESCE(SUM(litres_dispensed), 0) FROM fuel_transactions WHERE occurred_at >= NOW() - INTERVAL '7 days') AS weekly_litres,
          (SELECT COUNT(*) FROM flag_incidents WHERE status = 'OPEN') AS open_flags
        """
    ).fetchone()

    scope_clause, params = user_scope_clause(user)
    low_reserve_query = f"""
        SELECT d.code, d.name, d.district, d.fuel_reserve_litres, d.low_reserve_threshold
        FROM depots d
        {scope_clause}
          {'AND' if scope_clause else 'WHERE'} d.fuel_reserve_litres <= d.low_reserve_threshold
        ORDER BY d.fuel_reserve_litres ASC
    """
    low_reserve = conn.execute(low_reserve_query, params).fetchall()

    by_vehicle_type_query = f"""
        SELECT vt.name, COALESCE(SUM(ft.litres_dispensed), 0) AS litres_dispensed
        FROM vehicle_types vt
        LEFT JOIN vehicles v ON v.vehicle_type_id = vt.id
        LEFT JOIN fuel_transactions ft ON ft.unique_vehicle_id = v.unique_vehicle_id
          AND ft.occurred_at >= NOW() - INTERVAL '7 days'
        GROUP BY vt.name
        ORDER BY litres_dispensed DESC, vt.name
    """
    by_vehicle_type = conn.execute(by_vehicle_type_query).fetchall()

    flags_query = """
        SELECT fi.id, fi.flag_type, fi.severity, fi.description, fi.status, fi.created_at,
               fi.unique_vehicle_id
        FROM flag_incidents fi
        ORDER BY fi.created_at DESC
        LIMIT 15
    """
    flags = conn.execute(flags_query).fetchall()

    disputes = conn.execute(
        """
        SELECT id, unique_vehicle_id, description, status, created_at
        FROM disputes
        ORDER BY created_at DESC
        LIMIT 10
        """
    ).fetchall()

    return {
        "summary": jsonable(totals),
        "distribution_mode": get_setting(conn, "distribution_mode", "Manual"),
        "low_reserve": [jsonable(row) for row in low_reserve],
        "by_vehicle_type": [jsonable(row) for row in by_vehicle_type],
        "flags": [jsonable(row) for row in flags],
        "disputes": [jsonable(row) for row in disputes],
    }


@app.post("/api/flags/{flag_id}/block")
def block_flagged_vehicle(
    flag_id: UUID,
    user: dict[str, Any] = Depends(get_current_user),
    conn: psycopg.Connection[Any] = Depends(get_db),
) -> dict[str, str]:
    check_role(user, {"super_admin"})
    flag = conn.execute(
        "SELECT * FROM flag_incidents WHERE id = %s",
        (flag_id,),
    ).fetchone()
    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found.")

    conn.execute(
        "UPDATE vehicles SET status = 'BLOCKED', updated_at = NOW() WHERE unique_vehicle_id = %s",
        (flag["unique_vehicle_id"],),
    )
    conn.execute(
        "UPDATE flag_incidents SET status = 'BLOCKED' WHERE id = %s",
        (flag_id,),
    )
    log_action(conn, user["id"], "VEHICLE_BLOCKED", "vehicle", flag["unique_vehicle_id"], {"flag_id": str(flag_id)})
    conn.commit()
    return {"message": "Vehicle has been blocked pending investigation."}


@app.get("/", include_in_schema=False)
def serve_frontend_index() -> FileResponse:
    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=503,
            detail="Frontend build is not available. Build the React app before serving the unified container.",
        )
    return FileResponse(index_file)


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str) -> FileResponse:
    if full_path.startswith("api"):
        raise HTTPException(status_code=404, detail="API route not found.")

    if not FRONTEND_DIST_DIR.exists():
        raise HTTPException(
            status_code=503,
            detail="Frontend build is not available. Build the React app before serving the unified container.",
        )

    requested_path = (FRONTEND_DIST_DIR / full_path).resolve()
    if requested_path.is_file() and FRONTEND_DIST_DIR in requested_path.parents:
        return FileResponse(requested_path)

    return FileResponse(FRONTEND_DIST_DIR / "index.html")
