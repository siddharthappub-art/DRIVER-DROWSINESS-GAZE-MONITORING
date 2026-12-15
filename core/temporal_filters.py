import config

class TemporalFilterEngine:
    def __init__(self):
        self.eye_close_start = None
        self.yawn_start = None
        self.yawn_counted = False
        self.yawn_count = 0
        self.gaze_away_start = None

    def reset_timers(self):
        self.eye_close_start = None
        self.yawn_start = None
        self.yawn_counted = False
        self.gaze_away_start = None

    def update(self, bio, now_sec):
        microsleep_dur = 0.0
        if bio["is_closed"]:
            if self.eye_close_start is None:
                self.eye_close_start = now_sec
            microsleep_dur = now_sec - self.eye_close_start
        else:
            self.eye_close_start = None

        is_microsleep = (microsleep_dur >= config.MICROSLEEP_MIN_SEC) or (bio["perclos"] > config.PERCLOS_THRESHOLD_PCT)

        active_yawn_dur = 0.0
        if bio["mar"] > config.MAR_YAWN_THRESHOLD:
            if self.yawn_start is None:
                self.yawn_start = now_sec
            active_yawn_dur = now_sec - self.yawn_start
            if active_yawn_dur >= config.YAWN_MIN_SEC and not self.yawn_counted:
                self.yawn_count += 1
                self.yawn_counted = True
        else:
            self.yawn_start = None
            self.yawn_counted = False

        off_road = (abs(bio["yaw"]) > config.MIRROR_YAW_MIN_DEG) or (bio["pitch"] < config.PITCH_DOWN_THRESHOLD_DEG)
        gaze_dur = 0.0
        gaze_status = "FORWARD"

        if off_road:
            if self.gaze_away_start is None:
                self.gaze_away_start = now_sec
            gaze_dur = now_sec - self.gaze_away_start
            if gaze_dur < config.MIRROR_GRACE_MAX_SEC:
                gaze_status = "MIRROR_GRACE"
            elif gaze_dur <= config.DISTRACTION_MIN_SEC:
                gaze_status = "OFF_ROAD_WARN"
            else:
                gaze_status = "DISTRACTED"
        else:
            self.gaze_away_start = None

        return {
            "microsleep_dur": microsleep_dur,
            "is_microsleep": is_microsleep,
            "active_yawn_dur": active_yawn_dur,
            "yawn_count": self.yawn_count,
            "gaze_dur": gaze_dur,
            "gaze_status": gaze_status
        }