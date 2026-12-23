
import os
import json
import urllib.request
import urllib.error
import time
from datetime import datetime
from zoneinfo import ZoneInfo


# =====================================
# 1. 基础配置
# =====================================

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["TELEGRAM_CHANNEL"]

MODEL = "gemini-helium"

TZ = ZoneInfo("Asia/Singapore")


# =====================================
# 2. 七大内容方向
# =====================================

TOPICS = [
    "时尚穿搭与审美",
    "妆容、发型与女性魅力",
    "成年漫画角色艺术鉴赏",
    "漫画人物服装设计",
    "东亚女性审美文化",
    "时尚潮流与流行趋势",
    "成年角色设计与艺术分析"
]


# =====================================
# 3. 生成文章
# =====================================

def generate_post():

    now = datetime.now(TZ)

    # 新加坡时间三个发布时间
    slots = {
        9: "上午时尚专题",
        14: "下午艺术鉴赏专题",
        20: "晚间审美专题"
    }

    slot = min(
        slots,
        key=lambda h: abs(h - now.hour)
    )

    slot_name = slots[slot]

    # 根据日期和时间轮换主题
    day_number = now.timetuple().tm_yday

    slot_index = list(slots.keys()).index(slot)

    topic_index = (
        day_number * 3 + slot_index
    ) % len(TOPICS)

    topic = TOPICS[topic_index]

    print("当前新加坡时间：", now.strftime("%Y-%m-%d %H:%M"))
    print("发布时间段：", slot_name)
    print("本次文章主题：", topic)

    # =================================
    # 4. AI 写作提示词
    # =================================

    prompt = f"""
你是一位资深中文时尚杂志编辑，
擅长东亚女性审美、时尚穿搭、
妆容设计、漫画艺术与服装美学。

请为一个中文 Telegram 频道创作一篇
高质量、原创、有阅读价值的文章。

【频道定位】

东亚女性时尚审美与成年漫画艺术文化。

【本次文章方向】

{topic}

【本次发布时间】

{slot_name}

【日期】

{now.strftime("%Y-%m-%d")}

【文章要求】

1. 使用自然、优雅、有质感的中文。

2. 文章正文控制在300至500个中文字符左右。

3. 标题必须吸引人，具有时尚杂志的编辑感。

4. 正文需要有清晰的主题和完整的内容结构。

5. 可以适当使用Emoji，但不要过度使用。

6. 从色彩、服装、搭配、造型、
   艺术设计或审美文化等角度展开。

7. 文章要有实际审美价值，
   避免空洞、重复和泛泛而谈。

8. 结尾加入一个自然、有趣的互动问题，
   鼓励频道读者留言讨论。

9. 涉及漫画角色时，
   只能讨论明确为18岁以上的成年角色。

10. 不涉及未成年人、幼态角色、
    裸露或露骨性行为描写。

11. 不捏造真实人物、品牌数据、
    漫画作品名称或不存在的时尚事件。

12. 涉及时尚趋势时，
    不要编造未经证实的最新流行数据。

13. 每次文章尽量采用不同的切入角度，
    避免重复标题和相同表达。

14. 文章适合公开 Telegram 频道发布。

【输出格式】

第一行：文章标题

第二部分：完整文章正文

最后：互动问题

直接输出完整文章，
不要输出创作说明、分析或其他解释。
不要使用Markdown加粗符号。
"""

    # =================================
    # 5. Gemini API 请求
    # =================================

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{MODEL}:generateContent"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "maxOutputTokens": 8192,
            "temperature": 0.7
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

    # =================================
    # 6. 请求重试机制
    # =================================

    last_error = None
    data = None

    for attempt in range(4):

        try:

            with urllib.request.urlopen(
                request,
                timeout=90
            ) as response:

                data = json.loads(
                    response.read().decode("utf-8")
                )

            break

        except urllib.error.HTTPError as e:

            error_body = e.read().decode(
                "utf-8",
                errors="replace"
            )

            last_error = (
                f"HTTP {e.code}: {error_body}"
            )

            if e.code not in (
                429, 500, 502, 503, 504
            ):
                raise RuntimeError(
                    f"Gemini API 请求失败：{last_error}"
                ) from e

        except urllib.error.URLError as e:

            last_error = str(e)

        except TimeoutError as e:

            last_error = str(e)

        if attempt < 3:

            wait = 2 ** (attempt + 1)

            print(
                f"Gemini连接失败，等待{wait}秒后重试..."
            )

            time.sleep(wait)

    else:

        raise RuntimeError(
            f"Gemini请求4次均失败：{last_error}"
        )

    if not isinstance(data, dict):

        raise RuntimeError(
            "Gemini返回的数据格式不正确"
        )

    # =================================
    # 7. 提取 Gemini 生成内容
    # =================================

    candidates = data.get("candidates") or []

    if not candidates:

        print(
            "Gemini没有返回候选文案"
        )

        print(
            "Prompt反馈：",
            json.dumps(
                data.get("promptFeedback", {}),
                ensure_ascii=False
            )
        )

        raise RuntimeError(
            "Gemini没有返回有效候选文案"
        )

    candidate = candidates[0]

    content = candidate.get("content") or {}

    parts = content.get("parts") or []

    texts = [
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
        and part.get("text")
    ]

    post = "\n".join(texts).strip()

    finish_reason = candidate.get("finishReason")

      
    if finish_reason == "MAX_TOKENS" and not post:
        print("Gemini输出达到Token上限")
        print("完整返回数据：")
        print(json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ))

        raise RuntimeError(
            "Gemini没有返回正文，请检查完整API响应"
        )

    if not post:

        print(
            "Gemini结束原因：",
            finish_reason
        )

        print(
            "安全评级：",
            json.dumps(
                candidate.get("safetyRatings", []),
                ensure_ascii=False
            )
        )

        raise RuntimeError(
            "Gemini返回了空文案，请检查日志"
        )

    # 清理多余的Markdown符号
    post = post.replace("**", "").strip()

    if len(post) < 100:

        raise RuntimeError(
            f"生成文章过短，只有{len(post)}个字符"
        )

    if len(post) > 4000:

        raise RuntimeError(
            "文章超过Telegram消息长度限制"
        )

    print("Gemini生成成功！")
    print("文章长度：", len(post))

    return post


# =====================================
# 8. 发布到 Telegram
# =====================================

def publish(post):

    if not isinstance(post, str) or not post.strip():

        raise RuntimeError(
            "发布内容为空，取消发送"
        )

    url = (
        f"https://api.telegram.org/bot"
        f"{BOT_TOKEN}/sendMessage"
    )

    payload = {
        "chat_id": CHANNEL,
        "text": post,
        "disable_web_page_preview": True
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(
            payload,
            ensure_ascii=False
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as e:

        error_body = e.read().decode(
            "utf-8",
            errors="replace"
        )

        raise RuntimeError(
            f"Telegram HTTP错误：{e.code} {error_body}"
        ) from e

    if not result.get("ok"):

        raise RuntimeError(
            f"Telegram发布失败：{result}"
        )

    message_id = (
        result.get("result", {}).get("message_id")
    )

    print("Telegram发布成功！")
    print("Telegram消息ID：", message_id)


# =====================================
# 9. 主程序
# =====================================

if __name__ == "__main__":

    print("=" * 40)
    print("Telegram Auto Publisher")
    print("=" * 40)

    print("开始生成文章...")

    post = generate_post()

    print("\n文章生成完成：")
    print("-" * 40)
    print(post)
    print("-" * 40)

    print("\n正在发送到Telegram...")

    publish(post)

    print("\n全部任务执行成功！")
