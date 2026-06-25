# pir_sensor.py (新規作成)
import lgpio
import time

class PIRSensor:
    def __init__(self, pin=17, stable_time=2.0):
        self.pin = pin
        self.stable_time = stable_time  # 安定判定時間
        self.chip = lgpio.gpiochip_open(4)
        lgpio.gpio_claim_input(self.chip, self.pin)

        self.detection_start = None
        self.is_stable = False

    def check_motion(self):
        """安定した検知のみTrueを返す"""
        current = lgpio.gpio_read(self.chip, self.pin)

        if current == 1:  # 検知中
            if self.detection_start is None:
                self.detection_start = time.time()

            # 一定時間継続したら安定とみなす
            if time.time() - self.detection_start >= self.stable_time:
                self.is_stable = True
                return True
        else:  # 検知なし
            self.detection_start = None
            self.is_stable = False

        return False

    def cleanup(self):
        lgpio.gpiochip_close(self.chip)
