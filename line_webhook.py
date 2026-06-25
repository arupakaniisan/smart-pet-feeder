#!/usr/bin/env python3
"""
LINE Webhook受信サーバー
LINEからのメッセージを受信してモーターを制御
"""
from flask import Flask, request, abort
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import MessageEvent, TextMessage, TextSendMessage
import threading
import time

# グローバル変数でモーターコントローラーを保持
motor_controller = None
feeding_lock = threading.Lock()

class LineWebhookServer:
    def __init__(self, channel_access_token, channel_secret, motor_ctrl, port=5000):
        """
        Args:
            channel_access_token: LINEのチャネルアクセストークン
            channel_secret: LINEのチャネルシークレット
            motor_ctrl: MotorControllerインスタンス
            port: Webhookサーバーのポート番号
        """
        global motor_controller
        motor_controller = motor_ctrl

        self.line_bot_api = LineBotApi(channel_access_token)
        self.handler = WebhookHandler(channel_secret)
        self.port = port
        self.app = Flask(__name__)
        self.server_thread = None

        # Webhookエンドポイント設定
        @self.app.route("/callback", methods=['POST'])
        def callback():
            signature = request.headers['X-Line-Signature']
            body = request.get_data(as_text=True)

            try:
                self.handler.handle(body, signature)
            except InvalidSignatureError:
                abort(400)

            return 'OK'

        # ヘルスチェック用
        @self.app.route("/health", methods=['GET'])
        def health():
            return 'OK', 200

        # メッセージ受信時の処理
        @self.handler.add(MessageEvent, message=TextMessage)
        def handle_message(event):
            text = event.message.text.strip()
            user_message = text.lower()

            print(f"\n📩 LINEメッセージ受信: '{text}'")

            # コマンド判定
            if user_message in ['餌', '餌やり', '餌与える', 'feed', 'えさ']:
                self.feed_command(event.reply_token)

            elif user_message in ['状態', 'status', 'ステータス']:
                self.status_command(event.reply_token)

            elif user_message in ['ヘルプ', 'help', 'へるぷ']:
                self.help_command(event.reply_token)

            else:
                # 不明なコマンド
                reply_text = f"'{text}'は認識できませんでした\n'ヘルプ'と送信してコマンド一覧を確認してください"
                self.line_bot_api.reply_message(
                    event.reply_token,
                    TextSendMessage(text=reply_text)
                )

    def feed_command(self, reply_token):
        """餌やりコマンド処理"""
        global motor_controller, feeding_lock

        # 多重実行防止
        if feeding_lock.locked():
            self.line_bot_api.reply_message(
                reply_token,
                TextSendMessage(text="⚠️ 現在餌やり中です。少々お待ちください")
            )
            return

        with feeding_lock:
            try:
                # 即座に応答
                self.line_bot_api.reply_message(
                    reply_token,
                    TextSendMessage(text="🍖 餌やりを開始します...")
                )

                # モーター制御(別スレッドで実行)
                def feed_async():
                    time.sleep(0.5)  # 応答送信を待つ
                    success = motor_controller.feed(duration=2.0)

                    if success:
                        result_msg = "✅ 餌やり完了!\n\nペットが食べに来るか確認してください🐱"
                    else:
                        result_msg = "❌ 餌やりに失敗しました\nシステムを確認してください"

                    # 結果を通知(push_message)
                    try:
                        # user_idは環境変数から取得するか、ここに直接記述
                        from main import USER_ID
                        self.line_bot_api.push_message(
                            USER_ID,
                            TextSendMessage(text=result_msg)
                        )
                    except:
                        print(f"結果通知: {result_msg}")

                thread = threading.Thread(target=feed_async, daemon=True)
                thread.start()

            except Exception as e:
                print(f"❌ 餌やりエラー: {e}")
                self.line_bot_api.reply_message(
                    reply_token,
                    TextSendMessage(text=f"❌ エラーが発生しました: {str(e)}")
                )

    def status_command(self, reply_token):
        """状態確認コマンド"""
        from datetime import datetime
        status_text = f"""📊 システム状態

🕐 現在時刻: {datetime.now().strftime('%Y/%m/%d %H:%M:%S')}
✅ システム: 正常動作中
🍖 餌やり機能: 利用可能

コマンド一覧は'ヘルプ'と送信"""

        self.line_bot_api.reply_message(
            reply_token,
            TextSendMessage(text=status_text)
        )

    def help_command(self, reply_token):
        """ヘルプコマンド"""
        help_text = """📖 コマンド一覧

🍖 餌やり関連:
• 餌 / 餌やり / 餌与える
  → 餌を出します

📊 確認:
• 状態 / status
  → システム状態を表示

❓ その他:
• ヘルプ / help
  → このメッセージを表示

---
自動通知:
• ペット検知時
• 食事開始/終了時
に自動でメッセージが届きます"""

        self.line_bot_api.reply_message(
            reply_token,
            TextSendMessage(text=help_text)
        )

    def start(self):
        """Webhookサーバーを起動"""
        print(f"\n🌐 LINE Webhookサーバー起動中... (ポート: {self.port})")

        self.server_thread = threading.Thread(
            target=lambda: self.app.run(
                host='0.0.0.0',
                port=self.port,
                debug=False,
                use_reloader=False
            ),
            daemon=True
        )
        self.server_thread.start()
        time.sleep(2)

        print(f"✅ Webhookサーバー起動完了")
        print(f"   エンドポイント: http://localhost:{self.port}/callback")
        print(f"   ヘルスチェック: http://localhost:{self.port}/health")

    def stop(self):
        """サーバー停止"""
        print("Webhookサーバーを停止します...")
