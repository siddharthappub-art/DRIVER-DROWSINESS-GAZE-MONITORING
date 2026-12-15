import config

class AlertStateMachine:
    def evaluate(self, risk_score, is_occluded, is_calibrated):
        if not is_calibrated and not is_occluded:
            return {
                "state_id": 0,
                "state_name": "CALIBRATING",
                "color": (255, 200, 0),
                "action": "Hold natural gaze for baseline",
                "sound": None
            }

        if is_occluded:
            return {
                "state_id": 2,
                "state_name": "WARNING",
                "color": (0, 140, 255),
                "action": "DRIVER NOT DETECTED / CAMERA BLOCKED",
                "sound": "WARNING"
            }

        if risk_score >= config.SCORE_CRITICAL:
            return {
                "state_id": 3,
                "state_name": "CRITICAL HAZARD",
                "color": (0, 0, 255),
                "action": "EMERGENCY BRAKE / HAZARD TELEMETRY",
                "sound": "WARNING"
            }
        elif risk_score >= config.SCORE_WARNING:
            return {
                "state_id": 2,
                "state_name": "WARNING",
                "color": (0, 140, 255),
                "action": "LOUD BUZZER: WAKE UP / EYES ON ROAD",
                "sound": "WARNING"
            }
        elif risk_score >= config.SCORE_ADVISORY:
            return {
                "state_id": 1,
                "state_name": "ADVISORY",
                "color": (0, 255, 255),
                "action": "VISUAL CHIME: EARLY FATIGUE DETECTED",
                "sound": "ADVISORY"
            }
        else:
            return {
                "state_id": 0,
                "state_name": "NORMAL",
                "color": (0, 255, 0),
                "action": "NOMINAL DRIVING",
                "sound": None
            }