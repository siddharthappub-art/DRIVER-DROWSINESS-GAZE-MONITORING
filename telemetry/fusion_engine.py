import csv
import config

class CompositeFusionEngine:
    def __init__(self):
        self.can_schedule = {}
        self._load_can_csv()

    def _load_can_csv(self):
        try:
            with open(config.CAN_CSV_PATH, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    sec = int(float(row["second"]))
                    self.can_schedule[sec] = {
                        "speed_kmh": float(row.get("speed_kmh", 60.0)),
                        "steering_jerk": float(row.get("steering_jerk", 0.0))
                    }
        except FileNotFoundError:
            self.can_schedule = {}

    def get_simulated_can(self, elapsed_sec, manual_jerk=0.0):
        sec_idx = int(elapsed_sec) % 120
        row = self.can_schedule.get(sec_idx, {"speed_kmh": 65.0, "steering_jerk": 0.0})
        jerk = max(manual_jerk, row["steering_jerk"])
        return row["speed_kmh"], jerk

    def compute_score(self, bio, filters, is_calibrated, is_occluded, steering_jerk=0.0):
        if is_occluded:
            return config.OCCLUSION_OVERRIDE_SCORE

        if not is_calibrated:
            return 0.0

        eye_score = 0.0
        if filters["microsleep_dur"] >= config.MICROSLEEP_MIN_SEC:
            eye_score = min(65.0, 45.0 + (filters["microsleep_dur"] - config.MICROSLEEP_MIN_SEC) * 20.0)
        elif bio["perclos"] > config.PERCLOS_THRESHOLD_PCT:
            eye_score = min(55.0, 25.0 + (bio["perclos"] - config.PERCLOS_THRESHOLD_PCT) * 1.5)

        yawn_score = min(25.0, filters["yawn_count"] * 12.0)
        if filters["active_yawn_dur"] >= config.YAWN_MIN_SEC:
            yawn_score = max(yawn_score, 38.0)

        gaze_score = 0.0
        if filters["gaze_status"] == "DISTRACTED":
            extra_sec = max(0.0, filters["gaze_dur"] - config.DISTRACTION_MIN_SEC)
            gaze_score = min(45.0, 35.0 + extra_sec * 10.0)

        can_score = 15.0 if steering_jerk > 0.5 else 0.0

        total = eye_score + yawn_score + gaze_score + can_score
        return float(min(100.0, max(0.0, total)))