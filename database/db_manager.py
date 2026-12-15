import os
import sqlite3
from datetime import datetime

DB_PATH = "data/dms_fleet.db"

class DatabaseManager:
    def __init__(self, db_path=DB_PATH):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self._create_tables()
        self.telemetry_batch = []

    def _create_tables(self):
        cur = self.conn.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS drivers (
            driver_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            license_no TEXT UNIQUE NOT NULL,
            baseline_ear REAL DEFAULT 0.28,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trips (
            trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
            driver_id INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT,
            avg_risk_score REAL DEFAULT 0.0,
            max_risk_score REAL DEFAULT 0.0,
            total_yawns INTEGER DEFAULT 0,
            critical_alerts INTEGER DEFAULT 0,
            FOREIGN KEY (driver_id) REFERENCES drivers (driver_id)
        );

        CREATE TABLE IF NOT EXISTS telemetry_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id INTEGER NOT NULL,
            elapsed_sec REAL,
            ear REAL,
            perclos REAL,
            mar REAL,
            yaw REAL,
            pitch REAL,
            risk_score REAL,
            state_name TEXT,
            speed_kmh REAL,
            steering_jerk REAL,
            FOREIGN KEY (trip_id) REFERENCES trips (trip_id)
        );

        CREATE TABLE IF NOT EXISTS alert_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            event_type TEXT NOT NULL,
            risk_score REAL,
            details TEXT,
            FOREIGN KEY (trip_id) REFERENCES trips (trip_id)
        );
        """)
        self.conn.commit()

    def register_or_get_driver(self, name, license_no):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM drivers WHERE license_no = ?", (license_no,))
        row = cur.fetchone()
        if row:
            return dict(row)
        now = datetime.now().isoformat(timespec="seconds")
        cur.execute(
            "INSERT INTO drivers (name, license_no, created_at) VALUES (?, ?, ?)",
            (name, license_no, now)
        )
        self.conn.commit()
        return {"driver_id": cur.lastrowid, "name": name, "license_no": license_no, "baseline_ear": 0.28}

    def update_driver_baseline(self, driver_id, baseline_ear):
        self.conn.execute(
            "UPDATE drivers SET baseline_ear = ? WHERE driver_id = ?",
            (round(baseline_ear, 4), driver_id)
        )
        self.conn.commit()

    def start_trip(self, driver_id):
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.cursor()
        cur.execute("INSERT INTO trips (driver_id, start_time) VALUES (?, ?)", (driver_id, now))
        self.conn.commit()
        return cur.lastrowid

    def queue_telemetry(self, trip_id, elapsed_sec, bio, risk_score, state_name, speed_kmh, jerk):
        self.telemetry_batch.append((
            trip_id, round(elapsed_sec, 2), round(bio["ear"], 4), round(bio["perclos"], 2),
            round(bio["mar"], 4), round(bio["yaw"], 1), round(bio["pitch"], 1),
            round(risk_score, 1), state_name, round(speed_kmh, 1), round(jerk, 2)
        ))
        if len(self.telemetry_batch) >= 20:
            self.flush_telemetry()

    def flush_telemetry(self):
        if not self.telemetry_batch:
            return
        self.conn.executemany("""
            INSERT INTO telemetry_logs
            (trip_id, elapsed_sec, ear, perclos, mar, yaw, pitch, risk_score, state_name, speed_kmh, steering_jerk)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, self.telemetry_batch)
        self.conn.commit()
        self.telemetry_batch.clear()

    def log_alert_event(self, trip_id, event_type, risk_score, details):
        now = datetime.now().isoformat(timespec="seconds")
        self.conn.execute("""
            INSERT INTO alert_events (trip_id, timestamp, event_type, risk_score, details)
            VALUES (?, ?, ?, ?, ?)
        """, (trip_id, now, event_type, round(risk_score, 1), details))
        self.conn.commit()

    def end_trip(self, trip_id, total_yawns):
        self.flush_telemetry()
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.cursor()
        cur.execute("""
            SELECT COALESCE(AVG(risk_score), 0), COALESCE(MAX(risk_score), 0)
            FROM telemetry_logs WHERE trip_id = ?
        """, (trip_id,))
        avg_score, max_score = cur.fetchone()

        cur.execute("""
            SELECT COUNT(*) FROM alert_events
            WHERE trip_id = ? AND event_type IN ('WARNING', 'CRITICAL HAZARD', 'DRIVER_OCCLUDED')
        """, (trip_id,))
        crit_count = cur.fetchone()[0]

        self.conn.execute("""
            UPDATE trips
            SET end_time = ?, avg_risk_score = ?, max_risk_score = ?, total_yawns = ?, critical_alerts = ?
            WHERE trip_id = ?
        """, (now, round(avg_score, 1), round(max_score, 1), total_yawns, crit_count, trip_id))
        self.conn.commit()

    def close(self):
        self.flush_telemetry()
        self.conn.close()