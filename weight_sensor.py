#!/usr/bin/env python3
"""
ロードセル（HX711）制御モジュール - Raspberry Pi 5対応版
修正版：Ctrl+C対応、インデント修正、ノイズ除去の最適化
"""
import time
import lgpio

class WeightSensor:
    def __init__(self, dout_pin=5, pd_sck_pin=6, reference_unit=1):
        self.dout_pin = dout_pin
        self.pd_sck_pin = pd_sck_pin
        self.reference_unit = reference_unit

        # lgpioの初期化 (Raspberry Pi 5 は gpiochip4)
        try:
            self.chip = lgpio.gpiochip_open(4)
            lgpio.gpio_claim_input(self.chip, self.dout_pin)
            lgpio.gpio_claim_output(self.chip, self.pd_sck_pin, 0)
        except Exception as e:
            print(f"GPIO初期化エラー: {e}")
            raise

        self.offset = 0
        self.baseline_weight = 0
        self.eating_threshold = 5.0
        self.is_eating = False
        self.last_weight = 0

        self.power_up()
        time.sleep(0.1)
        self.reset()
        self.tare()

    def power_down(self):
        lgpio.gpio_write(self.chip, self.pd_sck_pin, 1)

    def power_up(self):
        lgpio.gpio_write(self.chip, self.pd_sck_pin, 0)

    def is_ready(self):
        return lgpio.gpio_read(self.chip, self.dout_pin) == 0

    def read_raw(self):
        timeout = time.time() + 1
        while not self.is_ready():
            if time.time() > timeout:
                raise TimeoutError("HX711読み取りタイムアウト")
            time.sleep(0.001)

        data = 0
        for i in range(24):
            lgpio.gpio_write(self.chip, self.pd_sck_pin, 1)
            # Pythonの速度的にsleepなしでも動作することが多いですが、安定のため極小sleep
            data = (data << 1) | lgpio.gpio_read(self.chip, self.dout_pin)
            lgpio.gpio_write(self.chip, self.pd_sck_pin, 0)

        # ゲイン設定(128倍)
        lgpio.gpio_write(self.chip, self.pd_sck_pin, 1)
        lgpio.gpio_write(self.chip, self.pd_sck_pin, 0)

        if data & 0x800000:
            data = data - 0x1000000
        return data

    def read_average(self, samples=10):
        values = []
        for _ in range(samples):
            try:
                values.append(self.read_raw())
            except TimeoutError:
                continue

        if not values:
            return None
        return sum(values) / len(values)

    def reset(self):
        self.power_down()
        time.sleep(0.1)
        self.power_up()

    def tare(self, samples=15):
        print("ゼロ点調整中...")
        val = self.read_average(samples)
        if val is not None:
            self.offset = val
            print(f"オフセット設定完了: {self.offset}")

    def calibrate(self, known_weight=100, samples=15):
        print(f"\n{known_weight}gの分銅を載せてEnterを押してください...")
        input()
        raw_value = self.read_average(samples)
        if raw_value is None:
            print("エラー: センサーから値を読み取れません")
            return 1

        self.reference_unit = (raw_value - self.offset) / known_weight
        print(f"✅ キャリブレーション完了: REFERENCE_UNIT = {self.reference_unit:.2f}")
        return self.reference_unit

    def get_current_weight(self, samples=5):
        """
        ノイズ除去を行い現在の重量を取得
        """
        weights = []
        for _ in range(samples):
            try:
                raw = self.read_raw()
                weight = (raw - self.offset) / self.reference_unit
                weights.append(weight)
            except (TimeoutError, Exception):
                # KeyboardInterruptをキャッチしないよう、Exceptionを指定
                continue
            time.sleep(0.01)

        if len(weights) < 3:
            return self.last_weight # 取得失敗時は前回の値を返す

        # 外れ値を除去して平均（中央付近の値を採用）
        weights.sort()
        mid_elements = weights[1:-1] if len(weights) > 2 else weights
        current = sum(mid_elements) / len(mid_elements)

        self.last_weight = current
        return current

    def set_baseline(self, samples=10):
        print("ベースライン設定中...")
        w = self.get_current_weight(samples)
        self.baseline_weight = w
        print(f"✅ ベースライン設定完了: {self.baseline_weight:.2f}g")
        return self.baseline_weight

    def check_eating_status(self):
        current = self.get_current_weight(samples=5)
        weight_change = current - self.baseline_weight

        # 閾値判定 (減少している場合)
        eating_now = weight_change < -self.eating_threshold
        status_changed = (eating_now != self.is_eating)

        event = None
        if status_changed:
            event = 'eating_started' if eating_now else 'eating_stopped'
            self.is_eating = eating_now

        return {
            'is_eating': eating_now,
            'current_weight': current,
            'weight_change': weight_change,
            'status_changed': status_changed,
            'event': event
        }

    def cleanup(self):
        try:
            self.power_down()
            lgpio.gpiochip_close(self.chip)
        except:
            pass
