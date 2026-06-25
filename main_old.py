#!/usr/bin/env python3
"""
ペット見守りシステム - メインプログラム
センサー統合 + LINE Webhook対応版
"""
import time
import os
import sys
from datetime import datetime
from weight_sensor import WeightSensor
from pir_sensor import PIRSensor
from motor_controller import MotorController
from line_notifier import LineNotifier
from line_webhook import LineWebhookServer

# ===== 設定 =====
# LINE設定
CHANNEL_ACCESS_TOKEN = "REDACTED_TOKEN"
CHANNEL_SECRET = "YOUR_CHANNEL_SECRET_HERE"  # LINEのチャネルシークレットを設定
USER_ID = "REDACTED_USER_ID"

# センサー設定
HX711_DOUT_PIN = 5
HX711_SCK_PIN = 6
REFERENCE_UNIT = 1  # キャリブレーション後に更新
PIR_PIN = 17
SERVO_PIN = 18

# 動作設定
CHECK_INTERVAL = 1.0  # メインループの間隔(秒)
EATING_THRESHOLD = 5.0  # 食事判定閾値(g)
MOTION_STABLE_TIME = 2.0  # PIRセンサー安定時間(秒)
WEBHOOK_PORT = 5000  # LINE Webhookポート

# カメラ設定
ENABLE_CAMERA = False  # カメラ機能を使う場合True
PHOTO_DIR = "/tmp/pet_photos"

def main():
    print("=" * 70)
    print("🐾 ペット見守りシステム起動中...")
    print("=" * 70)

    # ===== 初期化 =====
    print("\n[1/6] 重量センサー初期化中...")
    weight_sensor = WeightSensor(
        dout_pin=HX711_DOUT_PIN,
        pd_sck_pin=HX711_SCK_PIN,
        reference_unit=REFERENCE_UNIT
    )
    weight_sensor.eating_threshold = EATING_THRESHOLD

    print("\n[2/6] PIRセンサー初期化中...")
    pir_sensor = PIRSensor(
        pin=PIR_PIN,
        stable_time=MOTION_STABLE_TIME
    )

    print("\n[3/6] モーターコントローラー初期化中...")
    motor = MotorController(servo_pin=SERVO_PIN)

    print("\n[4/6] LINE通知モジュール初期化中...")
    line = LineNotifier(
        channel_access_token=CHANNEL_ACCESS_TOKEN,
        user_id=USER_ID
    )

    print("\n[5/6] LINE Webhookサーバー初期化中...")
    webhook_server = LineWebhookServer(
        channel_access_token=CHANNEL_ACCESS_TOKEN,
        channel_secret=CHANNEL_SECRET,
        motor_ctrl=motor,
        port=WEBHOOK_PORT
    )
    webhook_server.start()

    # カメラディレクトリ作成
    if ENABLE_CAMERA:
        os.makedirs(PHOTO_DIR, exist_ok=True)

    # ===== キャリブレーション =====
    print("\n[6/6] キャリブレーション")
    print("-" * 70)

    if REFERENCE_UNIT == 1:
        print("⚠️  REFERENCE_UNITが初期値です")
        print("キャリブレーションを実行しますか? (y/n): ", end="")
        if input().strip().lower() == 'y':
            known_weight = float(input("既知の重量(g)を入力: "))
            ref_unit = weight_sensor.calibrate(known_weight)
            print(f"\n📝 次回以降、main.pyの14行目を以下に変更してください:")
            print(f"   REFERENCE_UNIT = {ref_unit:.2f}")
            print("\nEnterを押して続行...")
            input()

    # ベースライン設定
    print("\n餌を満タンにしてEnterを押してください...")
    input()
    weight_sensor.set_baseline()

    # ===== 起動通知 =====
    startup_message = f"""🐾 ペット見守りシステム起動

📊 設定:
• 食事判定閾値: {EATING_THRESHOLD}g
• チェック間隔: {CHECK_INTERVAL}秒
• モーション検知: 有効
• LINE遠隔操作: 有効
• カメラ: {'有効' if ENABLE_CAMERA else '無効'}

⏰ 起動時刻: {datetime.now().strftime('%Y/%m/%d %H:%M:%S')}

監視を開始しました!

💡 使い方:
このトークで「餌」と送信すると
餌やりができます"""

    line.send_text(startup_message)

    # ===== メインループ =====
    print("\n" + "=" * 70)
    print("🚀 監視開始! (Ctrl+Cで終了)")
    print("=" * 70)
    print("\n💡 LINEで「餌」と送信すると餌やりできます")
    print("\n[時刻] [PIR] [重量] [状態]")
    print("-" * 70)

    motion_detected = False
    last_photo_time = 0

    try:
        while True:
            current_time = datetime.now().strftime('%H:%M:%S')

            # ===== PIRセンサーチェック =====
            motion_now = pir_sensor.check_motion()

            # モーション検知の状態変化
            if motion_now and not motion_detected:
                print(f"[{current_time}] 👀 動体検知!")
                motion_detected = True

            elif not motion_now and motion_detected:
                motion_detected = False

            # ===== 重量センサーチェック =====
            status = weight_sensor.check_eating_status()

            # コンソール出力
            motion_icon = "👀" if motion_now else "  "
            eating_icon = "🍽️" if status['is_eating'] else "⏸️"

            print(f"[{current_time}] {motion_icon} {eating_icon} "
                  f"{status['current_weight']:6.2f}g "
                  f"({status['weight_change']:+6.2f}g)")

            # ===== 食事状態変化の通知 =====
            if status['status_changed']:
                timestamp = datetime.now().strftime('%Y/%m/%d %H:%M:%S')

                if status['event'] == 'eating_started':
                    # 食事開始時: モーション検知中 かつ カメラ有効なら写真撮影
                    photo_path = None
                    if motion_now and ENABLE_CAMERA:
                        photo_path = capture_photo()

                    message = f"""🍽️ 食事開始を検出!

📅 日時: {timestamp}
⚖️  現在の重量: {status['current_weight']:.2f}g
📉 減少量: {-status['weight_change']:.2f}g

ペットが食事を始めました"""

                    # 写真がある場合は写真付きで送信
                    if photo_path:
                        line.send_text_with_image(message, photo_path)
                    else:
                        line.send_text(message)

                elif status['event'] == 'eating_stopped':
                    message = f"""✅ 食事終了

📅 日時: {timestamp}
⚖️  残量: {status['current_weight']:.2f}g
🍖 消費量: {-status['weight_change']:.2f}g

ペットが食事を終えました"""

                    line.send_text(message)

            # ===== 待機 =====
            time.sleep(CHECK_INTERVAL)

    except KeyboardInterrupt:
        print("\n\n🛑 システム終了処理中...")

        # 終了通知
        end_message = f"""🛑 ペット見守りシステム終了

📅 終了時刻: {datetime.now().strftime('%Y/%m/%d %H:%M:%S')}
⚖️  最終重量: {status['current_weight']:.2f}g

お疲れ様でした!"""

        line.send_text(end_message)

    except Exception as e:
        error_message = f"""⚠️ システムエラー

エラー内容: {str(e)}

システムを再起動してください"""

        line.send_text(error_message)
        print(f"\n❌ エラー: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # ===== クリーンアップ =====
        print("\nクリーンアップ中...")
        weight_sensor.cleanup()
        pir_sensor.cleanup()
        motor.cleanup()
        webhook_server.stop()
        line.cleanup()
        print("✅ システムを正常終了しました\n")


def capture_photo():
    """カメラで写真撮影"""
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        photo_path = os.path.join(PHOTO_DIR, f"pet_{timestamp}.jpg")

        # libcameraで撮影
        cmd = f"libcamera-jpeg -o {photo_path} -t 1 --width 1920 --height 1080"
        result = os.system(cmd)

        if result == 0 and os.path.exists(photo_path):
            print(f"📷 写真撮影成功: {photo_path}")
            return photo_path
        else:
            print("⚠️  写真撮影失敗")
            return None

    except Exception as e:
        print(f"❌ カメラエラー: {e}")
        return None


if __name__ == '__main__':
    main()
