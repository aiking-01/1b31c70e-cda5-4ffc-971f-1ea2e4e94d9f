import os
import requests
import google.generativeai as genai
from dotenv import load_dotenv

# .envファイルから環境変数を読み込む
load_dotenv()

# 1. Gemini APIの設定
api_key = os.environ.get("GEMINIAPI_KEY")
if not api_key:
    raise ValueError("GEMINIAPI_KEY が .env に設定されていません")

genai.configure(api_key=api_key)
model = genai.GenerativeModel('gemini-2.5-flash')

# リクエストのタイムアウト設定（秒）
REQUEST_TIMEOUT = 30

# VOICEVOXの設定（ローカルサーバー）
VOICEVOX_URL = "http://127.0.0.1:50021"
SPEAKER_ID = 3  # 3番が「ずんだもん（ノーマル）」

def generate_zundamon_voice(text, output_path="zundamon.wav"):
    """
    テキストをずんだもんの音声（WAV）に変換して保存する関数（バックグラウンド処理用）
    
    Args:
        text (str): 合成対象のテキスト
        output_path (str): 出力ファイルパス
    
    Returns:
        bool: 成功時 True、失敗時 False
    """
    # 入力バリデーション
    if not text or not isinstance(text, str) or text.strip() == "":
        print("エラーなのだ... テキストが空です")
        return False
    
    try:
        # ① 音声合成用のクエリを作成
        query_payload = {"text": text, "speaker": SPEAKER_ID}
        query_response = requests.post(
            f"{VOICEVOX_URL}/audio_query", 
            params=query_payload,
            timeout=REQUEST_TIMEOUT
        )
        query_response.raise_for_status()
        query_data = query_response.json()

        # ② クエリを元に音声波形を生成
        synth_payload = {"speaker": SPEAKER_ID}
        # イントネーションなどの細かなパラメータ(query_data)を辞書としてそのまま送信
        synth_response = requests.post(
            f"{VOICEVOX_URL}/synthesis", 
            params=synth_payload, 
            json=query_data,
            timeout=REQUEST_TIMEOUT
        )
        synth_response.raise_for_status()

        # ③ 音声データをファイルに書き込み
        with open(output_path, "wb") as f:
            f.write(synth_response.content)
        
        print(f"成功なのだ！ 音声ファイル『{output_path}』を保存したのだ。")
        return True

    except requests.exceptions.Timeout:
        print(f"エラーなのだ... リクエストがタイムアウトしました（{REQUEST_TIMEOUT}秒以上かかった）")
        return False
    except requests.exceptions.ConnectionError:
        print(f"エラーなのだ... VOICEVOXが起動しているか確認してほしいのだ（接続失敗）")
        return False
    except requests.exceptions.RequestException as e:
        print(f"エラーなのだ... VOICEVOXのリクエスト中にエラーが発生しました: {e}")
        return False
    except IOError as e:
        print(f"エラーなのだ... ファイル保存に失敗しました: {e}")
        return False
    except Exception as e:
        print(f"予期しないエラーが発生しました: {e}")
        return False

def get_gemini_response(prompt):
    """
    Gemini APIにプロンプトを投げて回答を取得する関数
    
    Args:
        prompt (str): プロンプト文字列
    
    Returns:
        str: Geminiの回答テキスト、またはエラー時は None
    """
    if not prompt or not isinstance(prompt, str) or prompt.strip() == "":
        print("エラーなのだ... プロンプトが空です")
        return None
    
    try:
        gemini_response = model.generate_content(prompt)
        
        # レスポンスの検証
        if not gemini_response or not hasattr(gemini_response, 'text'):
            print("エラーなのだ... Geminiからの応答が不正です")
            return None
        
        answer_text = gemini_response.text.strip()
        
        if not answer_text:
            print("エラーなのだ... Geminiが空の回答を返しました")
            return None
        
        return answer_text
    
    except ValueError as e:
        # APIキーエラーなど
        print(f"エラーなのだ... Gemini APIの設定エラー: {e}")
        return None
    except Exception as e:
        print(f"エラーなのだ... Gemini APIへのリクエスト中にエラーが発生しました: {e}")
        return None


# --- メイン処理 ---
if __name__ == "__main__":
    # Geminiにずんだもんっぽいセリフを作ってもらう
    prompt = "ずんだもちの魅力を、ずんだもんの口調（語尾に『〜なのだ』をつける）で1文で短く教えて"
    print("Geminiが考え中...")
    
    # Gemini APIに問い合わせ
    answer_text = get_gemini_response(prompt)
    
    if answer_text is None:
        print("Geminiからの回答取得に失敗したため、処理を中止します。")
    else:
        print(f"Geminiの回答: {answer_text}")

        # バックグラウンドで音声に変換
        print("VOICEVOXで音声に変換中...")
        success = generate_zundamon_voice(answer_text)
        
        if success:
            print("全ての処理が完了しました！")
        else:
            print("音声変換に失敗しました。")