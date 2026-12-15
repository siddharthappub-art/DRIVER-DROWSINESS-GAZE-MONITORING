import cv2
import numpy as np

class FramePreprocessor:
    def __init__(self, auto_low_light_thresh=55.0):
        self.auto_low_light_thresh = auto_low_light_thresh
        self.clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))

    def process(self, frame, force_night_mode=False):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))
        is_low_light = force_night_mode or (mean_brightness < self.auto_low_light_thresh)

        if not is_low_light:
            return frame, False, mean_brightness

        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l_eq = self.clahe.apply(l)
        enhanced = cv2.cvtColor(cv2.merge((l_eq, a, b)), cv2.COLOR_LAB2BGR)
        return enhanced, True, mean_brightness