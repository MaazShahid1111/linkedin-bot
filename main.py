import os
import sys
import json
import random
import textwrap
import requests
import feedparser
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from google import genai

MODE = sys.argv[1] if len(sys.argv) > 1 else "news"

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_KEY = os.environ["PIXABAY_API_KEY"]
LINKEDIN_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]
ORG_URN = os.environ["LINKEDIN_ORG_URN"]

client = genai.Client(api_key=GEMINI_KEY)

def get_24h_news():
    feeds = [
        "https://feeds." + "https://feedburner.com",
        "https://www." + "https://bleepingcomputer.com"
    ]
    headlines = []
    for url in feeds:
        feed = feedparser.parse(url)
        for entry in feed.entries[:4]:
            headlines.append(f"- {entry.title}: {entry.summary[:160]}")
    return "\n".join(headlines)

def get_reddit_meme():
    headers = {"User-Agent": "Mozilla/5.0 (CyberNewsBot/1.0)"}
    subreddits = ["cybersecuritymemes", "ProgrammerHumor"]
    random.shuffle(subreddits)
    for sub in subreddits:
        try:
            url = "https://www." + f"https://reddit.com{sub}/top.json?t=day&limit=10"
            r = requests.get(url, headers=headers, timeout=10)
            posts = r.json().get("data", {}).get("children", [])
            for p in posts:
                data = p["data"]
                img_url = data.get("url", "")
                if img_url.endswith((".jpg", ".jpeg", ".png")) and not data.get("over_18"):
                    img_bytes = requests.get(img_url, timeout=10).content
                    img_path = "post_image.jpg"
                    Image.open(BytesIO(img_bytes)).convert("RGB").save(img_path, quality=95)
                    return data.get("title", "Cybersecurity reality"), img_path
        except Exception:
            continue
    return None, None

def generate_content(mode, meme_title=None):
    if mode == "news":
        raw_news = get_24h_news()
        prompt = f"""
        You are a cybersecurity analyst writing a LinkedIn post about the last 24 hours in cyber.
        Raw news:
        {raw_news}

        STRICT RULES:
        1. Follow the 10-3-1 rule: Keep each line around 10 words max. Put a blank line between every sentence.
        2. Every 3rd line MUST include a strong, high-impact word (e.g., Breached, Exposed, Critical, Zero-Day, Compromised, Hijacked).
        3. End with ONE catchy, sharp closing line, followed by 4 relevant hashtags.
        4. Also provide 3 ultra-short bullet points (max 6 words each) summarizing the top 3 incidents to print onto an image card.

        Return ONLY valid JSON:
        {{"caption": "...", "card_title": "LAST 24H IN CYBER", "bullets": ["Incident 1", "Incident 2", "Incident 3"]}}
        """
    elif meme_title:
        prompt = f"""
        Write a short, witty LinkedIn post reacting to this cybersecurity meme title: "{meme_title}"

        STRICT RULES:
        1. Follow the 10-3-1 rule: Keep each line around 10 words max with a blank line between every sentence.
        2. Every 3rd line MUST include a strong, punchy word.
        3. End with ONE catchy closing line + 4 relevant hashtags.

        Return ONLY valid JSON:
        {{"caption": "...", "card_title": "", "bullets": []}}
        """
    else:
        prompt = """
        Write a sharp, engaging LinkedIn post sharing a critical cybersecurity lesson, attack tactic, or real-world breach takeaway.

        STRICT RULES:
        1. Follow the 10-3-1 rule: Keep each line around 10 words max with a blank line between every sentence.
        2. Every 3rd line MUST include a strong, punchy word.
        3. End with ONE catchy closing line + 4 relevant hashtags.
        4. Provide 2 short bullet points (max 6 words each) for an image card.

        Return ONLY valid JSON:
        {"caption": "...", "card_title": "CYBER REALITY CHECK", "bullets": ["Takeaway 1", "Takeaway 2"]}
        """

    res = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    return json.loads(res.text)

def create_branded_image(title, bullets, output_path="post_image.jpg"):
    query = random.choice(["cybersecurity+lock", "server+room+dark", "binary+code+blue", "network+security"])
    api_url = "https://" + f"https://pixabay.com{PIXABAY_KEY}&q={query}&image_type=photo&orientation=horizontal&per_page=20"
    r = requests.get(api_url, timeout=10)
    hits = r.json().get("hits", [])
    img_url = random.choice(hits)["largeImageURL"]

    img_data = requests.get(img_url, timeout=10).content
    img = Image.open(BytesIO(img_data)).convert("RGB").resize((1200, 1200))

    img = ImageEnhance.Brightness(img).enhance(0.28)
    draw = ImageDraw.Draw(img)

    title_font = ImageFont.truetype("assets/font-bold.ttf", 66)
    bullet_font = ImageFont.truetype("assets/font-bold.ttf", 46)

    draw.rectangle([(80, 110), (240, 126)], fill="#00E5FF")
    draw.text((80, 150), title.upper(), font=title_font, fill="#FFFFFF")

    y_offset = 310
    for b in bullets:
        wrapped = textwrap.fill(f"• {b}", width=34)
        draw.text((80, y_offset), wrapped, font=bullet_font, fill="#EAEAEA")
        y_offset += 190

    if os.path.exists("assets/logo.png"):
        logo = Image.open("assets/logo.png").convert("RGBA")
        logo.thumbnail((160, 160))
        img.paste(logo, (1200 - logo.width - 70, 1200 - logo.height - 70), logo)

    img.save(output_path, quality=95)
    return output_path

def post_to_linkedin(caption, image_path):
    headers = {
        "Authorization": f"Bearer {LINKEDIN_TOKEN}",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": "202411"
    }

    init_url = "https://api." + "https://linkedin.com"
    init_res = requests.post(
        init_url,
        headers=headers,
        json={"initializeUploadRequest": {"owner": ORG_URN}}
    )
    init_res.raise_for_status()
    init_data = init_res.json()

    upload_url = init_data["value"]["uploadUrl"]
    image_urn = init_data["value"]["image"]

    with open(image_path, "rb") as f:
        put_res = requests.put(upload_url, data=f, headers={"Authorization": f"Bearer {LINKEDIN_TOKEN}"})
        put_res.raise_for_status()

    post_url = "https://api." + "https://linkedin.com"
    post_payload = {
        "author": ORG_URN,
        "commentary": caption,
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED"},
        "content": {"media": {"title": "Cybersecurity Update", "id": image_urn}},
        "lifecycleState": "PUBLISHED"
    }
    res = requests.post(post_url, headers=headers, json=post_payload)
    print("LinkedIn Post Status:", res.status_code, res.text)
    res.raise_for_status()

if __name__ == "__main__":
    if MODE == "meme":
        meme_title, img_file = get_reddit_meme()
        if img_file:
            data = generate_content("meme", meme_title=meme_title)
        else:
            data = generate_content("fallback")
            img_file = create_branded_image(data["card_title"], data["bullets"])
    else:
        data = generate_content("news")
        img_file = create_branded_image(data["card_title"], data["bullets"])

    post_to_linkedin(data["caption"], img_file)
