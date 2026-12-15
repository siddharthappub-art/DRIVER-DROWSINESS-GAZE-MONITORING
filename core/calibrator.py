import numpy as np
import config

class DriverCalibrator:
    def __init__(self):
        self.start_time = None
        self.samples = []
        self.baseline_ear = config.DEFAULT_BASELINE_EAR
        self.is_complete = False

    def reset(self):
        self.start_time = None
        self.samples.clear()
        self.baseline_ear = config.DEFAULT_BASELINE_EAR
        self.is_complete = False

    def update(self, ear, now_sec):
        if self.start_time is None:
            self.start_time = now_sec

        elapsed = now_sec - self.start_time
        if not self.is_complete:
            if elapsed <= config.CALIBRATION_DURATION_SEC:
                if ear > 0.12:
                    self.samples.append(ear)
            else:
                if len(self.samples) >= 15:
                    self.baseline_ear = float(np.percentile(self.samples, 75))
                self.is_complete = True

        remaining = max(0.0, config.CALIBRATION_DURATION_SEC - elapsed)
        return self.is_complete, remaining, self.baseline_ear, self.baseline_ear * config.EAR_CLOSURE_RATIO