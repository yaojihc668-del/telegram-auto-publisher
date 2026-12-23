
import os
import json
import urllib.request
import urllib.error
import time
from datetime import datetime
from zoneinfo import ZoneInfo

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["TELEGRAM_CHANNEL"]

MODEL = "gemini-helium"
TZ = ZoneInfo("Asia/Singapore")


def generate_post():
    now = datetime.now(TZ)

    topics = {
        9: "东亚成年女性时尚、穿搭与优雅审美",
        14: "成年向漫画作品的艺术风格与角色鉴赏",
        20: "成年女性角色设计、魅力与漫画文化"
    }

    slot = min(topics, key=lambda h: abs(h - now.hour))
    topic = topics[slot]

    prompt = f"""
请为中文 Telegram 频道创作一篇原创帖子。

频道主题：东亚成年女性审美与成人向漫画文化。
本次主题：{topic}

要求：
1. 标题吸引人，正文约200至300字。
2. 中文自然流畅，适当使用Emoji。
3. 结尾加入互动问题。
4. 只讨论明确为18岁以上成年人的角色。
5. 内容保持非露骨，不描写性行为或裸露。
6. 不涉及未成年人或幼态角色。
7. 不捏造真实人物或漫画作品。
8. 适合公开Telegram频道发布。
9. 直接输出完整文案，不要解释。

日期：{now.strftime("%Y-%m-%d")}
"""

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{MODEL}:generateContent"
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "maxOutputTokens": 800
        }
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY
        },
        method="POST"
    )

    
    last_error = None

    for attempt in range(4):
        try:
            with urllib.request.urlopen(
                request, timeout=90
            ) as response:
                data = json.loads(
                    response.read().decode("utf-8")
                )
            break

        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            last_error = e

        except urllib.error.URLError as e:
            last_error = e

        if attempt < 3:
            wait = 2 ** (attempt + 1)
            print(f"Gemini连接失败，等待{wait}秒后重试...")
            time.sleep(wait)
    else:
        raise RuntimeError(
            f"Gemini请求4次均失败：{last_error}"
        ) from last_error

   
        candidates = data.get("candidates") or []
        
        if not candidates:
            print("Gemini没有返回候选文案")
            print("Prompt反馈：", json.dumps(
                data.get("promptFeedback", {}),
                ensure_ascii=False
            ))
            print("返回字段：", list(data.keys()))
            raise RuntimeError("Gemini没有返回有效候选文案")
        
        candidate = candidates[0]
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        
        texts = [
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and part.get("text")
        ]
        
        post = "\n".join(texts).strip()
        
        if not post:
            print("Gemini结束原因：", candidate.get("finishReason"))
            print("安全评级：", json.dumps(
                candidate.get("safetyRatings", []),
                ensure_ascii=False
            ))
            raise RuntimeError("Gemini返回了空文案，请检查日志")
        
        return post




def publish(post):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": CHANNEL,
        "text": post,
        "disable_web_page_preview": True
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram发布失败")

    print("Telegram发布成功！")


if __name__ == "__main__":
    print("开始生成文案...")
    post = generate_post()

    print("生成完成：")
    print(post)

    print("正在发送到Telegram...")
    publish(post)
