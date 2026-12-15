import cv2
from core.biometrics import LEFT_EYE, RIGHT_EYE, MOUTH

class HUDOverlay:
    def draw(self, frame, landmarks, fps, night_active, calib_done, calib_rem, base_ear,
             bio, filters, risk_score, state_info, jerk):
        h, w, _ = frame.shape
        color = state_info["color"]

        if landmarks:
            for group in (LEFT_EYE, RIGHT_EYE, MOUTH):
                for idx in group:
                    pt = (int(landmarks[idx].x * w), int(landmarks[idx].y * h))
                    cv2.circle(frame, pt, 2, (0, 255, 180), -1)

        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (430, 225), (15, 15, 20), -1)
        cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

        cv2.putText(frame, f"FPS: {int(fps)} | Night CLAHE [N]: {'ON' if night_active else 'OFF'}",
                    (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        if not calib_done:
            cv2.putText(frame, f"CALIBRATING BASELINE EAR... {calib_rem:.1f}s",
                        (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)
        else:
            cv2.putText(frame, f"RISK SCORE: {int(risk_score)}/100 [{state_info['state_name']}]",
                        (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)

        bar_w = int((risk_score / 100.0) * 390)
        cv2.rectangle(frame, (20, 78), (410, 92), (60, 60, 60), -1)
        cv2.rectangle(frame, (20, 78), (20 + bar_w, 92), color, -1)

        cv2.putText(frame, f"EAR: {bio['ear']:.2f} (Base:{base_ear:.2f}) | PERCLOS: {bio['perclos']:.1f}%",
                    (20, 118), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
        cv2.putText(frame, f"MAR: {bio['mar']:.2f} | Yawns: {filters['yawn_count']}",
                    (20, 142), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
        cv2.putText(frame, f"Yaw: {bio['yaw']:.1f} | Pitch: {bio['pitch']:.1f} | Gaze: {filters['gaze_status']}",
                    (20, 166), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
        cv2.putText(frame, f"Steering-Jerk Slider: {jerk:.2f}",
                    (20, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 220, 255), 1)
        cv2.putText(frame, f"ACTION: {state_info['action']}",
                    (20, 214), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        if state_info["state_id"] >= 2:
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), color, 6)

        return frame