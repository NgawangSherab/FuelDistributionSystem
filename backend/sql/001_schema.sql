CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS system_settings (
  key TEXT PRIMARY KEY,
  value_json JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS companies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  registration_no TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS depots (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id UUID NOT NULL REFERENCES companies (id) ON DELETE CASCADE,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  district TEXT NOT NULL,
  address TEXT NOT NULL,
  gps_lat DOUBLE PRECISION NOT NULL,
  gps_lng DOUBLE PRECISION NOT NULL,
  fuel_reserve_litres NUMERIC(12, 2) NOT NULL DEFAULT 0,
  low_reserve_threshold NUMERIC(12, 2) NOT NULL DEFAULT 1000,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vehicle_types (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL UNIQUE,
  identifier TEXT NOT NULL UNIQUE,
  fuel_type TEXT NOT NULL,
  quota_litres NUMERIC(10, 2) NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  username TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL,
  citizen_id TEXT NOT NULL,
  mobile_number TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (
    role IN ('super_admin', 'company_admin', 'depot_distributor', 'monitoring_user')
  ),
  password_hash TEXT NOT NULL,
  company_id UUID REFERENCES companies (id) ON DELETE SET NULL,
  depot_id UUID REFERENCES depots (id) ON DELETE SET NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  force_password_change BOOLEAN NOT NULL DEFAULT TRUE,
  mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  mfa_secret TEXT,
  failed_login_attempts INTEGER NOT NULL DEFAULT 0,
  locked_until TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vehicles (
  unique_vehicle_id TEXT PRIMARY KEY,
  registration_no TEXT NOT NULL,
  vehicle_type_id UUID NOT NULL REFERENCES vehicle_types (id),
  owner_cid TEXT NOT NULL,
  mobile_number TEXT NOT NULL,
  chassis_no TEXT,
  fuel_type TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'BLOCKED', 'INACTIVE')),
  current_qr_version INTEGER NOT NULL DEFAULT 1,
  current_qr_token TEXT NOT NULL,
  qr_payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (registration_no, vehicle_type_id)
);

CREATE TABLE IF NOT EXISTS quota_balances (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  unique_vehicle_id TEXT NOT NULL REFERENCES vehicles (unique_vehicle_id) ON DELETE CASCADE,
  period_start DATE NOT NULL,
  period_end DATE NOT NULL,
  quota_allocated NUMERIC(10, 2) NOT NULL,
  quota_used NUMERIC(10, 2) NOT NULL DEFAULT 0,
  quota_remaining NUMERIC(10, 2) NOT NULL,
  override_litres NUMERIC(10, 2) NOT NULL DEFAULT 0,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (unique_vehicle_id, period_start, period_end)
);

CREATE TABLE IF NOT EXISTS fuel_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  unique_vehicle_id TEXT NOT NULL REFERENCES vehicles (unique_vehicle_id) ON DELETE CASCADE,
  depot_id UUID NOT NULL REFERENCES depots (id),
  distributor_user_id UUID NOT NULL REFERENCES users (id),
  litres_dispensed NUMERIC(10, 2) NOT NULL,
  remaining_after NUMERIC(10, 2) NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  location_lat DOUBLE PRECISION NOT NULL,
  location_lng DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS flag_incidents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  unique_vehicle_id TEXT NOT NULL REFERENCES vehicles (unique_vehicle_id) ON DELETE CASCADE,
  transaction_id UUID REFERENCES fuel_transactions (id) ON DELETE SET NULL,
  flag_type TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('warning', 'suspicious', 'blocked')),
  description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'REVIEWED', 'BLOCKED', 'RESOLVED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS disputes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  unique_vehicle_id TEXT NOT NULL REFERENCES vehicles (unique_vehicle_id) ON DELETE CASCADE,
  owner_cid TEXT NOT NULL,
  description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'REVIEWED', 'RESOLVED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGSERIAL PRIMARY KEY,
  user_id UUID REFERENCES users (id) ON DELETE SET NULL,
  action TEXT NOT NULL,
  entity TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  details_json JSONB NOT NULL DEFAULT '{}'::JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vehicle_quota_overrides (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  unique_vehicle_id TEXT NOT NULL REFERENCES vehicles (unique_vehicle_id) ON DELETE CASCADE,
  litres NUMERIC(10, 2) NOT NULL,
  expires_at TIMESTAMPTZ,
  approved_by UUID NOT NULL REFERENCES users (id),
  reason TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_transactions_vehicle_time
  ON fuel_transactions (unique_vehicle_id, occurred_at DESC);

CREATE INDEX IF NOT EXISTS idx_flags_vehicle_time
  ON flag_incidents (unique_vehicle_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_vehicles_owner
  ON vehicles (owner_cid, registration_no);
