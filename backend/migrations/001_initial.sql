-- PostgreSQL schema for Site4Now (pg8001.site4now.net).
-- The application also creates these tables on startup.
-- Apply with the database login from the hosting panel. Do not put the password in this file.

CREATE TABLE IF NOT EXISTS telemetry (
  id SERIAL PRIMARY KEY,
  device_id VARCHAR(64) NOT NULL,
  sequence_number INTEGER NOT NULL,
  timestamp TIMESTAMPTZ NOT NULL,
  v1n DOUBLE PRECISION, v2n DOUBLE PRECISION, v3n DOUBLE PRECISION,
  v12 DOUBLE PRECISION, v23 DOUBLE PRECISION, v31 DOUBLE PRECISION,
  i1 DOUBLE PRECISION, i2 DOUBLE PRECISION, i3 DOUBLE PRECISION,
  neutral_current DOUBLE PRECISION,
  total_kw DOUBLE PRECISION, total_kva DOUBLE PRECISION, total_kvar DOUBLE PRECISION,
  average_pf DOUBLE PRECISION, pf1 DOUBLE PRECISION, pf2 DOUBLE PRECISION, pf3 DOUBLE PRECISION,
  frequency DOUBLE PRECISION,
  total_kwh DOUBLE PRECISION, total_kvah DOUBLE PRECISION, total_kvarh DOUBLE PRECISION,
  average_voltage_thd DOUBLE PRECISION,
  thd_v1n DOUBLE PRECISION, thd_v2n DOUBLE PRECISION, thd_v3n DOUBLE PRECISION,
  rssi DOUBLE PRECISION, snr DOUBLE PRECISION,
  communication_status VARCHAR(32),
  data_quality_status VARCHAR(32),
  origin VARCHAR(16),
  meter_online VARCHAR(16), rs485_ok VARCHAR(16), transmitter_ok VARCHAR(16),
  lora_ok VARCHAR(16), receiver_ok VARCHAR(16),
  field_sources TEXT,
  created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_telemetry_device_time ON telemetry (device_id, timestamp);
CREATE INDEX IF NOT EXISTS ix_telemetry_device_seq ON telemetry (device_id, sequence_number);

CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  username VARCHAR(64) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(16) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
  id SERIAL PRIMARY KEY,
  timestamp TIMESTAMPTZ NOT NULL,
  parameter_key VARCHAR(64) NOT NULL,
  message TEXT NOT NULL,
  severity VARCHAR(16) NOT NULL,
  actual_value DOUBLE PRECISION,
  threshold_value DOUBLE PRECISION,
  method VARCHAR(32) NOT NULL,
  reading_id INTEGER,
  acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
  acknowledged_by VARCHAR(64),
  acknowledged_at TIMESTAMPTZ,
  details TEXT,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS anomaly_thresholds (
  id SERIAL PRIMARY KEY,
  parameter_key VARCHAR(64) UNIQUE NOT NULL,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  warning_min DOUBLE PRECISION,
  warning_max DOUBLE PRECISION,
  critical_min DOUBLE PRECISION,
  critical_max DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS application_settings (
  id SERIAL PRIMARY KEY,
  plant_name VARCHAR(160) NOT NULL,
  plant_location VARCHAR(240) NOT NULL,
  plant_code VARCHAR(64) NOT NULL,
  timezone VARCHAR(64) NOT NULL,
  date_format VARCHAR(40),
  refresh_seconds INTEGER,
  stale_seconds INTEGER,
  retention_days INTEGER,
  nominal_voltage_ln DOUBLE PRECISION,
  nominal_voltage_ll DOUBLE PRECISION,
  ml_model VARCHAR(32),
  forecast_horizon VARCHAR(16),
  animation_enabled BOOLEAN,
  theme VARCHAR(16),
  shifts_json TEXT,
  shifts_configured BOOLEAN,
  report_period VARCHAR(16),
  csv_delimiter VARCHAR(4),
  expected_sample_seconds INTEGER
);

CREATE TABLE IF NOT EXISTS cloud_configurations (
  id SERIAL PRIMARY KEY,
  public_url VARCHAR(240) NOT NULL,
  ftp_host VARCHAR(160) NOT NULL,
  ftp_username VARCHAR(80) NOT NULL,
  db_host VARCHAR(160) NOT NULL,
  db_port INTEGER NOT NULL,
  db_name VARCHAR(80) NOT NULL,
  db_user VARCHAR(80) NOT NULL,
  db_password_enc TEXT,
  sslmode VARCHAR(16),
  last_test_ok BOOLEAN,
  last_test_message TEXT,
  last_test_at TIMESTAMPTZ,
  updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_history (
  id SERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL,
  target VARCHAR(64) NOT NULL,
  model_name VARCHAR(64) NOT NULL,
  horizon VARCHAR(16) NOT NULL,
  samples INTEGER NOT NULL,
  mae DOUBLE PRECISION,
  rmse DOUBLE PRECISION,
  r2 DOUBLE PRECISION,
  reliable BOOLEAN,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS report_history (
  id SERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL,
  period VARCHAR(16) NOT NULL,
  period_start TIMESTAMPTZ NOT NULL,
  period_end TIMESTAMPTZ NOT NULL,
  generated_by VARCHAR(64) NOT NULL,
  summary_json TEXT NOT NULL
);
