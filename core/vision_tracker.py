import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import config

class VisionTracker:
    def __init__(self):
        base_options = python.BaseOptions(model_asset_path=config.MODEL_PATH)
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
        self.face_lost_start = None
        self.start_ts_ms = None

    def detect(self, rgb_frame, now_sec):
        if self.start_ts_ms is None:
            self.start_ts_ms = int(now_sec * 1000)
        timestamp_ms = max(0, int(now_sec * 1000) - self.start_ts_ms)

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self.landmarker.detect_for_video(mp_image, timestamp_ms)

        if result.face_landmarks:
            self.face_lost_start = None
            return result.face_landmarks[0], False, 0.0

        if self.face_lost_start is None:
            self.face_lost_start = now_sec
        lost_duration = now_sec - self.face_lost_start
        is_occluded = lost_duration > config.OCCLUSION_MAX_SEC
        return None, is_occluded, lost_duration

    def close(self):
        self.landmarker.close()