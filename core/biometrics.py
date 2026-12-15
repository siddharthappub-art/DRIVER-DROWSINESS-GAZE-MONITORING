import cv2
import numpy as np
from collections import deque
import config

LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]
MOUTH = [61, 81, 311, 291, 402, 178]
POSE_INDICES = [1, 152, 33, 263, 61, 291]

MODEL_3D = np.array([
    (0.0, 0.0, 0.0),
    (0.0, -330.0, -65.0),
    (-225.0, 170.0, -135.0),
    (225.0, 170.0, -135.0),
    (-150.0, -150.0, -125.0),
    (150.0, -150.0, -125.0)
], dtype=np.float64)

class BiometricExtractor:
    def __init__(self):
        self.perclos_buffer = deque()

    def _aspect_ratio(self, landmarks, indices, w, h):
        pts = np.array([(landmarks[i].x * w, landmarks[i].y * h) for i in indices], dtype=np.float64)
        v1 = np.linalg.norm(pts[1] - pts[5])
        v2 = np.linalg.norm(pts[2] - pts[4])
        horiz = np.linalg.norm(pts[0] - pts[3])
        return float((v1 + v2) / (2.0 * horiz + 1e-6))

    def _head_pose(self, landmarks, w, h):
        img_pts = np.array([(landmarks[i].x * w, landmarks[i].y * h) for i in POSE_INDICES], dtype=np.float64)
        cam_matrix = np.array([[w, 0, w / 2.0], [0, w, h / 2.0], [0, 0, 1.0]], dtype=np.float64)
        dist_coeffs = np.zeros((4, 1))
        _, rvec, _ = cv2.solvePnP(MODEL_3D, img_pts, cam_matrix, dist_coeffs, flags=cv2.SOLVEPNP_ITERATIVE)
        rmat, _ = cv2.Rodrigues(rvec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)
        return float(angles[0]), float(angles[1]), float(angles[2])

    def compute(self, landmarks, w, h, now_sec, ear_threshold):
        left_ear = self._aspect_ratio(landmarks, LEFT_EYE, w, h)
        right_ear = self._aspect_ratio(landmarks, RIGHT_EYE, w, h)
        ear = (left_ear + right_ear) / 2.0
        mar = self._aspect_ratio(landmarks, MOUTH, w, h)
        pitch, yaw, roll = self._head_pose(landmarks, w, h)

        is_closed = ear < ear_threshold
        self.perclos_buffer.append((now_sec, 1 if is_closed else 0))
        while self.perclos_buffer and (now_sec - self.perclos_buffer[0][0]) > config.PERCLOS_WINDOW_SEC:
            self.perclos_buffer.popleft()

        closed_frames = sum(item[1] for item in self.perclos_buffer)
        perclos = (closed_frames / max(len(self.perclos_buffer), 1)) * 100.0

        return {
            "ear": ear,
            "mar": mar,
            "pitch": pitch,
            "yaw": yaw,
            "roll": roll,
            "is_closed": is_closed,
            "perclos": perclos
        }