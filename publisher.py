
import os
import json
import time
import uuid
import urllib.request
import urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo


# ==============================
# 1. 基础配置
# ==============================

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["TELEGRAM_CHANNEL"]

# 保留原来的文章模型
TEXT_MODEL = "gemini-helium"

# 专门负责生成原创图片的模型
IMAGE_MODEL = os.environ.get(
    "GEMINI_IMAGE_MODEL",
    "gemini-3.1-flash-image"
)

TZ = ZoneInfo("Asia/Singapore")

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/models/{model}:generateContent"
)


# ==============================
# 2. Gemini API 请求
# ==============================

def gemini_request(model, payload, timeout=180):

    url = GEMINI_URL.format(model=model)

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
                request,
                timeout=timeout
            ) as response:

                return json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as e:

            error_body = e.read().decode(
                "utf-8", errors="replace"
            )

            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(
                    f"Gemini API错误 {e.code}: {error_body}"
                ) from e

            last_error = error_body

        except urllib.error.URLError as e:
            last_error = str(e)

        if attempt < 3:
            wait = 2 ** (attempt + 1)
            print(f"Gemini连接失败，等待{wait}秒后重试...")
            time.sleep(wait)

    raise RuntimeError(
        f"Gemini请求4次均失败：{last_error}"
    )


# ==============================
# 3. 自动选择文章主题
# ==============================

def get_topic(now):

    topics = {
        9: (
            "东亚女性时尚穿搭、服装搭配、"
            "妆容、发型与优雅审美"
        ),

        14: (
            "成年漫画角色艺术鉴赏、"
            "漫画人物服装设计与视觉美学"
        ),

        20: (
            "东亚女性审美文化、"
            "时尚潮流、成年角色设计与艺术分析"
        )
    }

    slot = min(
        topics,
        key=lambda h: abs(h - now.hour)
    )

    return topics[slot]


# ==============================
# 4. Gemini 自动生成文章
# ==============================

def generate_post():

    now = datetime.now(TZ)
    topic = get_topic(now)

    print("当前新加坡时间：", now.strftime(
        "%Y-%m-%d %H:%M:%S"
    ))

    print("本次文章主题：", topic)

    prompt = f"""
你是一位资深中文时尚杂志编辑。

请为公开中文Telegram频道创作一篇原创时尚文章。

频道方向：
东亚女性时尚审美、服装设计、妆容、
发型、女性魅力、漫画艺术与流行文化。

本次主题：
{topic}

写作要求：

1. 正文300至500个中文字。
2. 使用高级时尚杂志的编辑风格。
3. 标题有吸引力，具有杂志专栏质感。
4. 文字自然优雅，有专业审美分析。
5. 适当使用Emoji，不要过度使用。
6. 可以讨论服装剪裁、色彩、材质、
   配饰、妆容、发型与视觉设计。
7. 漫画角色必须明确为18岁以上成年人。
8. 不涉及未成年人或幼态角色。
9. 内容保持健康、非露骨。
10. 不捏造真实人物、品牌新闻或漫画作品。
11. 结尾加入一个自然的互动问题。
12. 直接输出完整文章，不要解释创作过程。

日期：{now.strftime("%Y-%m-%d")}
"""

    payload = {
        "contents": [{
            "parts": [{
                "text": prompt
            }]
        }],
        "generationConfig": {
            "maxOutputTokens": 1600
        }
    }

    data = gemini_request(
        TEXT_MODEL,
        payload
    )

    candidates = data.get("candidates") or []

    if not candidates:
        raise RuntimeError(
            "Gemini没有返回文章候选内容："
            + json.dumps(
                data.get("promptFeedback", {}),
                ensure_ascii=False
            )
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

    if not post:
        raise RuntimeError(
            "Gemini返回了空文章，结束原因："
            + str(candidate.get("finishReason"))
        )

    print("文章生成成功！")
    print(post)

    return post


# ==============================
# 5. 根据文章生成原创图片
# ==============================

def generate_image(post):

    print("正在生成原创AI图片...")

    image_prompt = f"""
Create one original premium fashion editorial image.

The image should visually match this Chinese article:

{post}

Art direction:

- Elegant East Asian adult woman, clearly age 25 or older.
- Sophisticated fashion magazine photography and illustration aesthetics.
- Beautiful, tasteful and professional styling.
- Carefully designed outfit, hairstyle and makeup.
- Refined colors, fabrics and accessories.
- Premium editorial lighting and composition.
- Visually rich but clean background.
- Suitable for a public fashion and art Telegram channel.
- Original fictional adult model, not a real person.
- Fully clothed, non-sexual and non-explicit.
- No minors, no youthful-looking characters.
- No text, captions, logos, watermarks or signatures.

Create a visually striking image.
Aspect ratio: 3:2 landscape.
"""

    payload = {
        "contents": [{
            "parts": [{
                "text": image_prompt
            }]
        }],
        "generationConfig": {
            "responseModalities": [
                "TEXT",
                "IMAGE"
            ],
            "imageConfig": {
                "aspectRatio": "3:2"
            }
        }
    }

    data = gemini_request(
        IMAGE_MODEL,
        payload,
        timeout=240
    )

    candidates = data.get("candidates") or []

    if not candidates:
        raise RuntimeError(
            "图片模型没有返回候选内容："
            + json.dumps(
                data.get("promptFeedback", {}),
                ensure_ascii=False
            )
        )

    parts = (
        candidates[0]
        .get("content", {})
        .get("parts", [])
    )

    for part in parts:

        if not isinstance(part, dict):
            continue

        image_data = (
            part.get("inlineData")
            or part.get("inline_data")
        )

        if image_data and image_data.get("data"):

            import base64

            image_bytes = base64.b64decode(
                image_data["data"]
            )

            mime_type = image_data.get(
                "mimeType",
                image_data.get(
                    "mime_type",
                    "image/png"
                )
            )

            if not mime_type.startswith("image/"):
                raise RuntimeError(
                    "Gemini返回的文件不是图片"
                )

            print("原创图片生成成功！")

            return image_bytes, mime_type

    raise RuntimeError(
        "Gemini没有返回图片数据，请检查图片模型权限及API响应"
    )


# ==============================
# 6. Telegram图文发布
# ==============================

def publish(post, image_bytes, mime_type):

    print("正在向Telegram发送图文...")

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/sendPhoto"
    )

    boundary = "----TelegramBoundary" + uuid.uuid4().hex

    fields = {
        "chat_id": CHANNEL,
        "caption": post
    }

    body = bytearray()

    for name, value in fields.items():

        body.extend(
            f"--{boundary}\r\n".encode()
        )

        body.extend(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        )

        body.extend(
            str(value).encode("utf-8")
        )

        body.extend(b"\r\n")

    extension = (
        "jpg" if mime_type == "image/jpeg"
        else "png"
    )

    body.extend(
        f"--{boundary}\r\n".encode()
    )

    body.extend(
        (
            'Content-Disposition: form-data; '
            f'name="photo"; filename="fashion.{extension}"\r\n'
        ).encode()
    )

    body.extend(
        f"Content-Type: {mime_type}\r\n\r\n".encode()
    )

    body.extend(image_bytes)
    body.extend(b"\r\n")

    body.extend(
        f"--{boundary}--\r\n".encode()
    )

    request = urllib.request.Request(
        url,
        data=bytes(body),
        headers={
            "Content-Type": (
                f"multipart/form-data; boundary={boundary}"
            )
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=60
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as e:

        error_body = e.read().decode(
            "utf-8", errors="replace"
        )

        raise RuntimeError(
            f"Telegram发布错误 {e.code}: {error_body}"
        ) from e

    if not result.get("ok"):

        raise RuntimeError(
            "Telegram图文发布失败："
            + json.dumps(
                result,
                ensure_ascii=False
            )
        )

    print("Telegram图文发布成功！")

    return result


# ==============================
# 7. 自动运行
# ==============================

if __name__ == "__main__":

    print("=" * 40)
    print("Telegram AI自动图文发布系统")
    print("=" * 40)

    try:

        print("\n第一步：生成时尚文章")

        post = generate_post()

        print("\n第二步：生成原创AI图片")

        image_bytes, mime_type = generate_image(post)

        print("\n第三步：发布Telegram图文")

        publish(
            post,
            image_bytes,
            mime_type
        )

        print("\n全部任务完成！")
        print("文章和原创图片已经发送到Telegram。")

    except Exception as e:

        print("\n自动发布失败：")
        print(str(e))

        raise
