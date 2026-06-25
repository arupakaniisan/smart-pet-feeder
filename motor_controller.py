#!/usr/bin/env python3
"""
モーターコントローラー - サーボモーター制御
"""
import lgpio
import time

class MotorController:
    def __init__(self, servo_pin=18):
        """
        Args:
            servo_pin: サーボモーターのGPIOピン番号
        """
        self.servo_pin = servo_pin
        self.chip = lgpio.gpiochip_open(4)  # Raspberry Pi 5
        lgpio.gpio_claim_output(self.chip, self.servo_pin, 0)

        print(f"✅ モーターコントローラー初期化完了 (GPIO{servo_pin})")

    def feed(self, duration=1.0):
        """
        サーボを回転させて餌を出す
        Args:
            duration: 動作時間(秒)
        """
        print(f"🍖 餌やり開始 ({duration}秒間)")

        try:
            # PWM制御(50Hz)
            cycles = int(duration * 50)

            for i in range(cycles):
                # 90度位置(1.5ms パルス)
                lgpio.gpio_write(self.chip, self.servo_pin, 1)
                time.sleep(0.0015)
                lgpio.gpio_write(self.chip, self.servo_pin, 0)
                time.sleep(0.0185)

            # サーボを0度に戻す
            for i in range(10):
                lgpio.gpio_write(self.chip, self.servo_pin, 1)
                time.sleep(0.001)  # 1ms = 0度
                lgpio.gpio_write(self.chip, self.servo_pin, 0)
                time.sleep(0.019)

            print("✅ 餌やり完了")
            return True

        except Exception as e:
            print(f"❌ 餌やりエラー: {e}")
            return False

    def test_servo(self):
        """サーボモーターのテスト動作"""
        print("サーボテスト開始...")

        # 0度
        print("  0度")
        for _ in range(50):
            lgpio.gpio_write(self.chip, self.servo_pin, 1)
            time.sleep(0.001)
            lgpio.gpio_write(self.chip, self.servo_pin, 0)
            time.sleep(0.019)

        time.sleep(0.5)

        # 90度
        print("  90度")
        for _ in range(50):
            lgpio.gpio_write(self.chip, self.servo_pin, 1)
            time.sleep(0.0015)
            lgpio.gpio_write(self.chip, self.servo_pin, 0)
            time.sleep(0.0185)

        time.sleep(0.5)

        # 180度
        print("  180度")
        for _ in range(50):
            lgpio.gpio_write(self.chip, self.servo_pin, 1)
            time.sleep(0.002)
            lgpio.gpio_write(self.chip, self.servo_pin, 0)
            time.sleep(0.018)

        time.sleep(0.5)

        # 0度に戻す
        print("  0度に戻す")
        for _ in range(50):
            lgpio.gpio_write(self.chip, self.servo_pin, 1)
            time.sleep(0.001)
            lgpio.gpio_write(self.chip, self.servo_pin, 0)
            time.sleep(0.019)

        print("✅ サーボテスト完了")

    def cleanup(self):
        """クリーンアップ"""
        try:
            # サーボを0度に戻してから終了
            for _ in range(20):
                lgpio.gpio_write(self.chip, self.servo_pin, 1)
                time.sleep(0.001)
                lgpio.gpio_write(self.chip, self.servo_pin, 0)
                time.sleep(0.019)

            lgpio.gpiochip_close(self.chip)
            print("モーターコントローラーをシャットダウンしました")
        except:
            pass
