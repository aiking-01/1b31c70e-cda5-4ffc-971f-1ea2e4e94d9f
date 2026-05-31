import os
import time
import requests
import speech_recognition as sr
import pygame
import google.generativeai as genai
from dotenv import load_dotenv

# 1. 環境変数の読み込みとGeminiの設定
load_dotenv()
api_key = os.environ.get("GEMINI_API_KEYS")
genai.configure(api_key=api_key)

# ずんだもん用のシステム指示
model = genai.GenerativeModel(
    model_name='gemini-2.5-flash',
    system_instruction=(
        "あなたは「ずんだもん」というキャラクターです。フレンドリーで少し生意気な口調で、語尾には必ず『〜なのだ』『〜のだ』をつけて、"
        "音声読み上げに適した短い文章（2〜3文程度）で簡潔に答えてください。"
    )
)

# VOICEVOXの設定
VOICEVOX_URL = "http://127.0.0.1:50021"
SPEAKER_ID = 3  # ずんだもん（ノーマル）
WAV_PATH = "response.wav"

def play_audio(file_path):
    """音声を仮想オーディオケーブル（またはスピーカー）に出力する関数"""
    try:
        # VTube Studioと同期させるため、デバイス名を指定して初期化
        pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, devicename="CABLE Input (VB-Audio Virtual Cable)")
        pygame.mixer.init()
        
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.quit()
    except Exception as e:
        print(f"【音声再生エラー】再生に失敗したなのだ（デバイス名を確認してほしいのだ）: {e}")

def text_to_speech(text, output_path=WAV_PATH):
    """VOICEVOX APIを使ってテキストを音声ファイルに変換する"""
    try:
        query_res = requests.post(f"{VOICEVOX_URL}/audio_query", params={"text": text, "speaker": SPEAKER_ID})
        query_res.raise_for_status()
        query_data = query_res.json()

        synth_res = requests.post(f"{VOICEVOX_URL}/synthesis", params={"speaker": SPEAKER_ID}, json=query_data)
        synth_res.raise_for_status()

        with open(output_path, "wb") as f:
            f.write(synth_res.content)
        return True
    except Exception as e:
        print(f"【エラー】VOICEVOXとの連携に失敗したのだ: {e}")
        return False

def process_ai_stream(user_text):
    """ユーザーのテキストを受け取ってGemini→VOICEVOXで返答する共通処理"""
    print("[思考中] Geminiが考えているのだ...")
    response = model.generate_content(user_text)
    reply_text = response.text.strip()
    print(f"ずんだもん: {reply_text}")

    print("[発声中] 喋るのだ！")
    if text_to_speech(reply_text):
        play_audio(WAV_PATH)

def handle_text_mode():
    """1. 手入力（テキスト入力）モードの処理"""
    print("\n--- ⌨️ 手入力モード起動なのだ！ ---")
    print("メッセージを入力してEnterを押してほしいのだ。（終了するには『終了』か『バイバイ』、または Ctrl+C）")
    
    while True:
        user_text = input("\nあなた（テキスト入力）: ").strip()
        if not user_text:
            continue
            
        if "終了" in user_text or "バイバイ" in user_text:
            break
            
        process_ai_stream(user_text)

def handle_voice_mode():
    """2. 音声入力（マイク入力）モードの処理"""
    recognizer = sr.Recognizer()
    mic = sr.Microphone()

    print("\n--- 🎤 音声入力モード起動なのだ！ ---")
    print("マイクに向かって話しかけてみてほしいのだ...（終了するには『終了』と発言するか Ctrl+C）")

    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=1)
        
        while True:
            try:
                print("\n[待機中] 聞いているのだ...")
                audio = recognizer.listen(source, phrase_time_limit=10)
                
                print("[認識中] 言葉を解析しているのだ...")
                user_text = recognizer.recognize_google(audio, language="ja-JP")
                print(f"あなた（音声入力）: {user_text}")

                if "終了" in user_text or "バイバイ" in user_text:
                    break

                process_ai_stream(user_text)

            except sr.UnknownValueError:
                pass  # 聞き取れなかった場合はスルーして待機に戻る
            except sr.RequestError as e:
                print(f"音声認識サービスのエラーなのだ: {e}")
                time.sleep(2)

def execute_closing_ceremony():
    """💡 Ctrl+C や終了ワードを検知したときに、Geminiで終了の挨拶を作って喋る関数"""
    print("\n\n[中断検知] 終了処理に入ったのだ！Geminiで挨拶を生成中...")
    
    closing_reply = "お疲れ様でしたなのだ！また一緒におしゃべりしようこなのだ！" # バックアップ
    try:
        # Geminiに最後の挨拶を考えてもらう
        closing_prompt = "ユーザーが対話システムを終了しようとしています。これまでの感謝を伝えつつ、ずんだもんらしく終わりの挨拶を考えて喋ってほしいのだ。"
        response = model.generate_content(closing_prompt)
        closing_reply = response.text.strip()
    except Exception as api_err:
        print(f"【システム警告】終了セリフの自動生成に失敗したため、固定の挨拶を使用するのだ: {api_err}")
        
    print(f"ずんだもん: {closing_reply}")
    
    # 最後の挨拶専用のファイル名（closing.wav）で再生
    if text_to_speech(closing_reply, "closing.wav"):
        print("[発声中] 最後の挨拶を喋っているのだ...")
        play_audio("closing.wav")

if __name__ == "__main__":
    # VOICEVOX起動確認
    try:
        requests.get(VOICEVOX_URL)
    except requests.exceptions.ConnectionError:
        print("【警告】VOICEVOXアプリが起動していないのだ！起動してからもう一度実行してほしいのだ。")
        exit()

    print("\n=========================================")
    print("     ずんだもんAI対話システム (切替版)    ")
    print("=========================================")
    print("1 : ⌨️ 手入力（テキストでタイピング）")
    print("2 : 🎤 音声入力（マイクで話しかける）")
    
    choice = input("モードを選んで数字を入力してほしいのだ (1 or 2): ").strip()
    
    # 全体を一つの大きな try-except で包むことで、どこで Ctrl+C が押されても確実にキャッチします
    try:
        if choice == "1":
            handle_text_mode()
        elif choice == "2":
            handle_voice_mode()
        else:
            print("正しい数字を選んでほしかったのだ！終了するのだ。")
            exit()
            
        # 通常の終了ワード（バイバイなど）でループを抜けてきた場合もここで挨拶
        execute_closing_ceremony()

    except KeyboardInterrupt:
        # 💡 実行中にいつでも「Ctrl + C」が押されたらここへ強制ジャンプ！
        execute_closing_ceremony()
        
    print("[システム] 安全にシステムを終了したのだ。おつかれさまでした！")