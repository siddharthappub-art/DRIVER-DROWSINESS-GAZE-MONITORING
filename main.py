import sys
import time
import cv2
import config
from core.preprocessor import FramePreprocessor
from core.vision_tracker import VisionTracker
from core.biometrics import BiometricExtractor
from core.calibrator import DriverCalibrator
from core.temporal_filters import TemporalFilterEngine
from telemetry.fusion_engine import CompositeFusionEngine
from telemetry.state_machine import AlertStateMachine
from telemetry.logger import TelemetryLogger
from ui.audio_player import AudioAlertPlayer
from ui.hud_overlay import HUDOverlay

WINDOW_NAME = "VTX-T3-02 Edge DMS Telemetry"


def _noop(_):
    pass


def main():
    driver_name = sys.argv[1] if len(sys.argv) > 1 else "Demo Driver"
    driver_license = sys.argv[2] if len(sys.argv) > 2 else "DRV-001"

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    cv2.namedWindow(WINDOW_NAME)
    cv2.createTrackbar("Steering Jerk %", WINDOW_NAME, 0, 100, _noop)

    preprocessor = FramePreprocessor()
    tracker = VisionTracker()
    biometrics = BiometricExtractor()
    calibrator = DriverCalibrator()
    filters = TemporalFilterEngine()
    fusion = CompositeFusionEngine()
    state_machine = AlertStateMachine()
    logger = TelemetryLogger(driver_name=driver_name, driver_license=driver_license)
    audio = AudioAlertPlayer()
    hud = HUDOverlay()

    force_night = False
    simulate_dark = False
    use_csv_can = False

    session_start = time.time()
    prev_time = session_start
    last_flush_time = session_start

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        now = time.time()
        elapsed = now - session_start
        fps = 1.0 / max(now - prev_time, 1e-5)
        prev_time = now

        # CC-05: Dark-frame simulation toggle ('d') + adaptive night-cabin enhancement ('n')
        if simulate_dark:
            frame = cv2.convertScaleAbs(frame, alpha=0.25, beta=0)

        processed_frame, night_active, _ = preprocessor.process(frame, force_night_mode=force_night)
        h, w, _ = processed_frame.shape
        rgb = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)

        # CC-03: Face detection & >2.0s occlusion fail-safe
        landmarks, is_occluded, _ = tracker.detect(rgb, now)

        bio = {
            "ear": 0.0,
            "mar": 0.0,
            "pitch": 0.0,
            "yaw": 0.0,
            "roll": 0.0,
            "is_closed": False,
            "perclos": 0.0,
        }
        filt = {
            "microsleep_dur": 0.0,
            "is_microsleep": False,
            "active_yawn_dur": 0.0,
            "yawn_count": filters.yawn_count,
            "gaze_dur": 0.0,
            "gaze_status": "LOST",
        }

        if landmarks is not None:
            # Use active threshold before updating baseline so samples accumulate cleanly
            current_thresh = getattr(calibrator, "ear_threshold", calibrator.baseline_ear * 0.78)
            bio = biometrics.compute(landmarks, w, h, now, current_thresh)

            # 10-second per-driver baseline calibration (accumulates real EAR samples)
            calib_done, calib_rem, base_ear, ear_thresh = calibrator.update(bio["ear"], now)

            # Re-evaluate eye closure with the newly updated threshold
            bio["is_closed"] = bio["ear"] < ear_thresh

            # CC-01 (anti-blink/PERCLOS), CC-02 (mirror-check grace), CC-04 (yawn advisory)
            filt = filters.update(bio, now)
        else:
            calib_done = calibrator.is_complete
            calib_rem = 0.0
            base_ear = calibrator.baseline_ear
            filters.reset_timers()

        slider_jerk = cv2.getTrackbarPos("Steering Jerk %", WINDOW_NAME) / 100.0
        if use_csv_can:
            _, jerk = fusion.get_simulated_can(elapsed, slider_jerk)
        else:
            jerk = slider_jerk

        # Composite Risk Score (0–100) & Graduated Alert State Machine (States 0–3)
        risk_score = fusion.compute_score(bio, filt, calib_done, is_occluded, steering_jerk=jerk)
        state_info = state_machine.evaluate(risk_score, is_occluded, calib_done)

        audio.trigger(state_info["sound"], now)
        logger.log(elapsed, fps, bio, filt, risk_score, state_info, night_active, jerk)

        # Periodically flush CSV every 1.5s so dashboard.py updates live during the session
        if (now - last_flush_time) >= 1.5 and hasattr(logger, "export_csv"):
            try:
                logger.export_csv()
            except Exception:
                pass
            last_flush_time = now

        output_frame = hud.draw(
            processed_frame,
            landmarks,
            fps,
            night_active,
            calib_done,
            calib_rem,
            base_ear,
            bio,
            filt,
            risk_score,
            state_info,
            jerk,
        )

        cv2.imshow(WINDOW_NAME, output_frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("n"):
            force_night = not force_night
        elif key == ord("d"):
            simulate_dark = not simulate_dark
        elif key == ord("t"):
            use_csv_can = not use_csv_can
        elif key == ord("r"):
            calibrator.reset()

    csv_path = logger.export_csv()
    print(f"Session telemetry exported to: {csv_path}")
    tracker.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()