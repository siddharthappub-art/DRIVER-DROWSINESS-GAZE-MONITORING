import os
import csv
import time
from datetime import datetime
import config

class TelemetryLogger:
    def __init__(self, driver_name="Demo Driver", driver_license="DRV-001", flush_interval=1.0):
        self.driver_name = driver_name
        self.driver_license = driver_license
        self.flush_interval = flush_interval
        self.buffer = []
        os.makedirs(config.EXPORT_DIR, exist_ok=True)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_id = "".join(c for c in self.driver_license if c.isalnum() or c in ("-", "_")) or "DRV"
        self.filepath = os.path.join(config.EXPORT_DIR, f"dms_session_{safe_id}_{stamp}.csv")

        headers = [
            "DriverName", "DriverLicense", "ElapsedSec", "FPS", "EAR", "PERCLOS_60s",
            "MAR", "YawnCount", "YawDeg", "PitchDeg", "GazeStatus", "RiskScore",
            "State", "Action", "NightMode", "SteeringJerk"
        ]
        with open(self.filepath, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)

        self.last_flush = time.time()

    def log(self, elapsed_sec, fps, bio, filters, risk_score, state_info, night_active, jerk):
        self.buffer.append([
            self.driver_name,
            self.driver_license,
            round(elapsed_sec, 2),
            round(fps, 1),
            round(bio["ear"], 4),
            round(bio["perclos"], 2),
            round(bio["mar"], 4),
            filters["yawn_count"],
            round(bio["yaw"], 1),
            round(bio["pitch"], 1),
            filters["gaze_status"],
            round(risk_score, 1),
            state_info["state_name"],
            state_info["action"],
            int(night_active),
            round(jerk, 2)
        ])

        now = time.time()
        if now - self.last_flush >= self.flush_interval:
            self.flush()
            self.last_flush = now

    def flush(self):
        if not self.buffer:
            return
        with open(self.filepath, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(self.buffer)
        self.buffer.clear()

    def export_csv(self):
        self.flush()
        return self.filepath