#lineテキスト,画像送信モジュール
import os
import time
import subprocess
import threading
from datetime import datetime
from flask import Flask, send_from_directory
from linebot import LineBotApi
from linebot.models import ImageSendMessage, TextSendMessage
from linebot.exceptions import LineBotApiError

class LineNotifier:
    def __init__(self, channel_access_token, user_id, image_dir='/home/kobo/PetWatcher/raspberrypi/LINE/test/3/images', web_port=8080):
        self.line_bot_api = LineBotApi(channel_access_token)
        self.user_id = user_id
        self.image_dir = image_dir
        self.web_port = web_port
        self.ngrok_url = None
        self.ngrok_process = None
        self.server_thread = None

        os.makedirs(self.image_dir, exist_ok=True)

    def setup_image_server(self):
        app = Flask(__name__)

        @app.route('/images/<path:filename>')
        def serve_image(filename):
            return send_from_directory(self.image_dir, filename)

        @app.route('/health')
        def health_check():
            return 'OK', 200

        print("Webサーバー起動中...")
        self.server_thread = threading.Thread(
            target=lambda: app.run(host='0.0.0.0', port=self.web_port, debug=Flase, use_reloader=False),
            daemon=True
        )
        self.server_thread.start()
        time.sleep(2)
        print(f"Flask Webサーバ起動完了（ポート: {self.web_port}）")

        print("ngrok起動中...")
        self.ngrok_process = subprocess.Popen(
            ['ngrok', 'http', str(self.web_port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        time.sleep(3)

        try:
            import requests
            response = requests.get('http://localhost:4040/api/tunnels')
            data = response.json()

            for tunnel in data['tunnels']:
                if tunnel['proto'] == 'https':
                    self.ngrok_url = tunnel['public_url']
                    break

            if self.ngrok_url:
                print(f"ngrok起動成功: {self.ngrok_url}")
                return True
            else:
                print("ngrok URL取得失敗")
                return False

        except Exception as e:
            print(f"ngrok接続エラー: {e}")
            return False

    def send_text(self, message):
        try:
            self.line_bot_api.push_message(
                self.user_id,
                TextSendMessage(text=message)
            )
            print(f"テキスト送信成功: {message[:30]}...")
            return True

        except LineBotApiError as e:
            print(f"LINE API エラー: {e.status_code} - {e.error.message}")
            return False
        except Exception as e:
            print(f"予期せぬエラー: {e}")
            return False

    def send_text_with_image(self, message, image_path):
        if not self.ngrok_url:
            print("ngrokが起動していません．setup_image_server()を先に実行してください")
            return False

        try:
            self.send_text(message)

            filename = os.path.basename(image_path)
            target_path = os.path.join(self.image_dir, filename)
            if os.path.abspath(image_path) != os.path.abspath(target_path):
                import shutil
                sutil.copy2(image_path, target_path)

            image_url = f"{self.ngrok_url}/images/{filename}:"
            return True

        except LineBotApiError as e:
            print(f"LINE APIエラー: {e.status_code} - {e.error.message}")
            if e.status_code == 400:
                print(f"画像URLを確認: {image_url}")
            return False
        except Exception as e:
            print(f"予期せぬエラー: {e}")
            return False

    def cleanup(self):
        if self.ngrok_process:
            self.ngrok_process.terminate()
            print("ngrokを終了しました")
