import os
import re
import time
import queue
import threading
import requests
import pygame
import pytchat
import google.generativeai as genai
from dotenv import load_dotenv

# =====================================================================
# 1. 初期設定と環境変数の読み込み
# =====================================================================
load_dotenv()

API_KEYS = [k.strip() for k in os.environ.get("GEMINI_API_KEYS", "").split(",") if k.strip()]
current_key_index = 0

def configure_next_gemini_key():
    global current_key_index
    
    if not API_KEYS:
        print("【致命的エラー】.envに『GEMINI_API_KEYS』が正しく設定されていないなのだ！")
        return False
        
    current_key_index = (current_key_index + 1) % len(API_KEYS)
    next_key = API_KEYS[current_key_index]
    
    genai.configure(api_key=next_key)
    print(f"\n🔄 【システム】APIエラーを検知したため、{current_key_index + 1}番目のキーに自動切り替えしたなのだ！")
    return True

if API_KEYS:
    genai.configure(api_key=API_KEYS[0])
else:
    print("【警告】APIキーが読み込めなかったなのだ。.envファイルを確認してほしいのだ。")

model = genai.GenerativeModel(
    model_name='gemini-2.5-flash',
    system_instruction=(
        "あなたは「ずんだもん」というキャラクターです。フレンドリーで少し生意気な口調で、語尾には必ず『〜なのだ』『〜のだ』をつけて、"
        "音声読み上げに適した短い文章（2文程度）で簡潔に答えてください。\n"
        "【重要】人種差別、宗教、政治、暴力、誹謗中傷、性的な話題には一切触れず、それらの質問には「その話はパスなのだ！」のように短く受け流してください。"
    )
)

VOICEVOX_URL = "http://127.0.0.1:50021"
SPEAKER_ID = 3
WAV_PATH = "live_response.wav"

# =====================================================================
# 2. 安全性対策
# =====================================================================
NG_WORDS = [
    "死ね", "しね", "バカ", "ばか", "馬鹿", "殺す", "ころす", "不細工", "ぶさいく", 
    "黒人", "白人", "黄色人種", "キリスト", "イスラム", "仏教", "神様", "宗教", 
    "政治", "選挙", "右翼", "左翼"
]

def is_safe_comment(text):
    if not text.strip():
        return False
    for word in NG_WORDS:
        if word in text:
            print(f"【ブロック】NGワード『{word}』が含まれるため無視したなのだ。")
            return False
    return True

# =====================================================================
# 3. 音声出力・VOICEVOX連動
# =====================================================================
def play_audio(file_path):
    try:
        pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, devicename="CABLE Input (VB-Audio Virtual Cable)")
        pygame.mixer.init()
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.quit()
    except Exception as e:
        print(f"【音声再生エラー】再生に失敗したなのだ（デバイス名が違う可能性あり）: {e}")

def text_to_speech(text, output_path=WAV_PATH):
    try:
        query_res = requests.post(f"{VOICEVOX_URL}/audio_query", params={"text": text, "speaker": SPEAKER_ID}, timeout=5)
        query_res.raise_for_status()
        query_data = query_res.json()

        synth_res = requests.post(f"{VOICEVOX_URL}/synthesis", params={"speaker": SPEAKER_ID}, json=query_data, timeout=10)
        synth_res.raise_for_status()

        with open(output_path, "wb") as f:
            f.write(synth_res.content)
        return True
    except Exception as e:
        print(f"【VOICEVOX APIエラー】音声変換に失敗したなのだ: {e}")
        return False

# =====================================================================
# 4. コメント順番待ち（キューシステム）処理
# =====================================================================
comment_queue = queue.Queue()

def comment_processing_worker():
    while True:
        author_name, comment_text = comment_queue.get()
        print(f"\n[処理開始] {author_name}さんのコメント: {comment_text}")
        
        for retry in range(3):
            try:
                prompt = f"{author_name}さんから『{comment_text}』というコメントが届いたのだ。これに対して返事をしてほしいのだ。"
                response = model.generate_content(prompt)
                reply_text = response.text.strip()
                print(f"ずんだもん: {reply_text}")

                if text_to_speech(reply_text):
                    play_audio(WAV_PATH)
                break

            except Exception as e:
                error_str = str(e)
                print(f"【エラー発生】返答生成または音声変換で問題が起きたなのだ: {e}")

                # retry_delay の秒数をエラーメッセージから抽出して待機
                retry_match = re.search(r"retry_delay\s*\{\s*seconds:\s*(\d+)", error_str)
                if retry_match:
                    wait_seconds = int(retry_match.group(1)) + 2
                    print(f"⏳ [{wait_seconds}秒待機中] APIの指示に従って待つのだ...")
                    time.sleep(wait_seconds)
                else:
                    time.sleep(3)

                if not configure_next_gemini_key():
                    break

        comment_queue.task_done()
        time.sleep(0.5)

# =====================================================================
# 5. YouTubeライブコメントの監視・取得処理
# =====================================================================
def fetch_youtube_comments(video_id):
    chat = pytchat.create(video_id=video_id)
    print(f"[システム] YouTubeライブ（ID: {video_id}）への接続に成功したのだ！")
    print("[システム] コメントの待ち受けを開始したのだ...\n")
    print("※配信を終了するには、ターミナルで『Ctrl + C』を押してほしいのだ！\n")
    
    while chat.is_alive():
        try:
            for c in chat.get().sync_items():
                if is_safe_comment(c.message):
                    if comment_queue.qsize() < 1:
                        comment_queue.put((c.author.name, c.message))
                        print(f"[受付] {c.author.name}さんのコメントを待機列に追加（現在 {comment_queue.qsize()}件待ち）")
                    else:
                        print(f"[制限] コメントが多すぎるため、{c.author.name}さんのコメントはスキップしたなのだ。")
        except Exception as e:
            print(f"【YouTube読込エラー】コメント取得中に一時的な問題が発生したなのだ: {e}")
        time.sleep(1)

# =====================================================================
# 6. メイン実行部
# =====================================================================
if __name__ == "__main__":
    try:
        requests.get(VOICEVOX_URL, timeout=3)
    except requests.exceptions.ConnectionError:
        print("【警告】VOICEVOXアプリが起動していないのだ！起動してからもう一度実行してほしいのだ。")
        exit()

    print("=========================================")
    print("     👑 AI VTuber 全自動配信システム 👑     ")
    print("=========================================")
    target_id = input("YouTubeライブの【ビデオID】を入力してほしいのだ: ").strip()
    
    if not target_id:
        print("IDが入力されなかったなのだ。終了するのだ。")
        exit()

    worker_thread = threading.Thread(target=comment_processing_worker, daemon=True)
    worker_thread.start()

    try:
        fetch_youtube_comments(target_id)

    except KeyboardInterrupt:
        print("\n\n[中断検知] Ctrl+Cが押されたのだ！配信終了の挨拶を生成中...")
        
        closing_text = "配信を終了するのだ！見に来てくれてありがとうなのだ、おつかれさまでしたなのだー！"
        print(f"ずんだもん: {closing_text}")
        
        try:
            if text_to_speech(closing_text, "closing.wav"):
                print("[発声中] 最後の挨拶を喋っているのだ...")
                play_audio("closing.wav")
        except Exception as e:
            print(f"【終了時エラー】最後の音声出力中に問題が発生したなのだ: {e}")
            
        print("[システム] 安全にシステムを終了したのだ。おつかれさまでした！")