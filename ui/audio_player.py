import time
import pygame
import config

class AudioAlertPlayer:
    def __init__(self):
        self.enabled = True
        self.last_play_time = 0.0
        try:
            pygame.mixer.init()
            self.chime = pygame.mixer.Sound(config.ADVISORY_SOUND_PATH)
            self.buzzer = pygame.mixer.Sound(config.WARNING_SOUND_PATH)
        except Exception:
            self.enabled = False
            self.chime = None
            self.buzzer = None

    def trigger(self, sound_type, now_sec):
        if not self.enabled or sound_type is None:
            return
        cooldown = 1.2 if sound_type == "WARNING" else 3.0
        if now_sec - self.last_play_time < cooldown:
            return
        self.last_play_time = now_sec
        if sound_type == "WARNING" and self.buzzer:
            self.buzzer.play()
        elif sound_type == "ADVISORY" and self.chime:
            self.chime.play()