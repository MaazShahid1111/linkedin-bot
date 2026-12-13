import os
import re
import sys
import random
import requests
import feedparser
from io import BytesIO
from PIL import Image
from google import genai

MODE = sys.argv[1] if len(sys.argv) > 1 else "news"

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_KEY = os.environ["PIXABAY_API_KEY"]
LINKEDIN_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]
ORG_URN = os.environ["LINKEDIN_ORG_URN"]

client = genai.Client(api_key=GEMINI_KEY)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

FEED_THN = "".join(["https://", "feeds.", "feedburner.", "com/TheHackersNews"])
FEED_BC = "".join(["https://", "www.", "bleepingcomputer.", "com/feed/"])
MEME_API = "".join(["https://", "meme-api.", "com/gimme/"])
PIXABAY_API = "".join(["https://", "pixabay.", "com/api/?key="])
LI_INIT_URL = "".join(["https://", "api.", "linkedin.", "com/rest/images?action=initializeUpload"])
LI_POST_URL = "".join(["https://", "api.", "linkedin.", "com/rest/posts"])

BRIEF = """
Brand: PentestApp (pentestapp.tech), powered by Nexus Zero 2.7.
Audience: Startup founders, SaaS companies, website owners, SMBs, and tech teams.
Positioning: Help customers understand which risks actually apply to their stack and what to fix first.
Selling Points: Discover exposed external assets; identify relevant CVEs; analyze real stack applicability; controlled vulnerability verification; evidence-backed remediation reports; continuous asset change monitoring.
Pricing (USD - NEVER invent discounts or other prices):
- Basic: Free (one-time baseline assessment).
- Pro: $99 one-time | $149/mo | $1,399/yr (includes 10 assets; extra: $3 one-time, $1.50/mo, $15/yr).
- Premium: $199 one-time | $249/mo | $2,700/yr (includes 10 assets; extra: $5 one-time, $3/mo, $30/yr).
STRICT GUARDRAILS: NEVER claim "zero false positives", "guaranteed security", "100% coverage", or "GDPR compliance". No AI fluff, no markdown asterisks (**), and no emoji spam.
"""

ANGLES = [
    "Educational: Why raw scanners bury small teams in noise instead of verifying real stack impact.",
    "Problem/Solution: Forgotten staging subdomains and exposed assets found via external mapping.",
    "Direct Pitch: Start with a free Basic assessment on pentestapp.tech, or upgrade to Pro ($99 one-time / $149/mo for 10 assets).",
    "Founder Focus: Shipping fast shouldn't mean guessing which CVEs actually affect live production.",
    "Continuous Monitoring: Attack surfaces change every deploy—how Nexus Zero 2.7 tracks emerging risks."
]

def extract_og_image(url):
    try:
        html = requests.get(url, headers=HEADERS, timeout=10).text
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
        if not m:
            m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.I)
        if m:
            raw = requests.get(m.group(1), headers=HEADERS, timeout=10).content
            img = Image.open(BytesIO(raw)).convert("RGB")
            if img.width >= 400 and img.height >= 250:
                img.save("post_image.jpg", quality=95)
                return "post_image.jpg"
    except Exception:
        pass
    return None

def get_human_photo(funny=False):
    queries = ["stressed+businessman+laptop", "confused+man+computer", "tired+office+worker+desk"] if funny else [
        "startup+team+office+laptop", "business+meeting+laptop+office", "developer+coding+office+desk"
    ]
    url = f"{PIXABAY_API}{PIXABAY_KEY}&q={random.choice(queries)}&image_type=photo&category=business&orientation=horizontal&safesearch=true&per_page=20"
    hits = requests.get(url, timeout=10).json().get("hits", [])
    if not hits:
        hits = requests.get(f"{PIXABAY_API}{PIXABAY_KEY}&q=office+work+laptop&image_type=photo&category=business&per_page=20", timeout=10).json().get("hits", [])
    raw = requests.get(random.choice(hits)["largeImageURL"], timeout=10).content
    Image.open(BytesIO(raw)).convert("RGB").save("post_image.jpg", quality=95)
    return "post_image.jpg"

def get_news():
    articles = []
    for feed_url in [FEED_THN, FEED_BC]:
        for e in feedparser.parse(feed_url).entries[:4]:
            articles.append({"title": e.title, "link": e.link, "summary": re.sub(r"<[^>]+>", "", e.summary)[:240]})
    random.shuffle(articles)
    img_path, lead, rest = None, None, []
    for a in articles:
        if not img_path:
            img = extract_og_image(a["link"])
            if img:
                img_path, lead = img, a
                continue
        rest.append(a)
    ordered = ([lead] if lead else []) + rest
    if not img_path:
        img_path = get_human_photo(funny=False)
    digest = "\n".join([f"Story {i+1}: {a['title']} - {a['summary']}" for i, a in enumerate(ordered[:3])])
    return digest, img_path

def get_meme():
    subs = ["cybersecuritymemes", "ProgrammerHumor"]
    random.shuffle(subs)
    for s in subs:
        try:
            memes = requests.get(f"{MEME_API}{s}/5", timeout=10).json().get("memes", [])
            for p in memes:
                u = p.get("url", "")
                if u.endswith((".jpg", ".jpeg", ".png")) and not p.get("nsfw"):
                    raw = requests.get(u, timeout=10).content
                    Image.open(BytesIO(raw)).convert("RGB").save("post_image.jpg", quality=95)
                    return p.get("title", "Developer security life"), "post_image.jpg"
        except Exception:
            continue
    return None, get_human_photo(funny=True)

def write_post(mode, ctx=""):
    rules = (
        "RULES: Plain text ONLY—never use markdown asterisks (**) or formatting symbols. "
        "Keep every line strictly 6-9 words max so lines never wrap awkwardly. "
        "Group 2 related short lines together (single newline), with a blank line only between distinct sections. "
        "Sound like a sharp human security engineer, never AI fluff. End with 3-4 hashtags."
    )
    if mode == "news":
        prompt = f"Write a daily cyber briefing from these 3 stories (Story 1 MUST be first to match the image):\n{ctx}\n{rules}\nLayout:\n[Strong 1-line hook, max 9 words]\n\n1. [Story 1 title, max 8 words]\n[1 short impact line, max 9 words]\n\n2. [Story 2 title, max 8 words]\n[1 short impact line, max 9 words]\n\n3. [Story 3 title, max 8 words]\n[1 short impact line, max 9 words]\n\nStay updated on daily cyber threats — follow PentestApp.\n\n#CyberSecurity #InfoSec #ThreatIntel #CISO"
    elif mode == "pitch":
        prompt = f"Write a high-converting LinkedIn post for PentestApp using ONLY this angle:\nAngle: {random.choice(ANGLES)}\n{BRIEF}\n{rules}\nLayout:\n[1-line hook on a real business security problem, max 9 words]\n\n[2 short lines on why it hurts startups/SMBs, max 9 words/line]\n[1 short line on what raw scanners miss, max 9 words]\n\n[2 short lines on how Nexus Zero 2.7 at pentestapp.tech verifies real risks, max 9 words/line]\n[1 short CTA line mentioning pentestapp.tech free Basic or Pro plan, max 9 words]\n\n[1 sharp question to spark founder/CTO comments, max 9 words]\n\n#CyberSecurity #AppSec #PenTesting #Startups"
    else:
        prompt = f"Write a witty LinkedIn caption reacting to this meme: '{ctx}'\n{rules}\nLayout:\n[2 short punchy lines joking about the meme with 1-2 emojis, max 9 words/line]\n[1 short punchline, max 8 words]\n\nStay updated on daily cyber threats — follow PentestApp. 🛡️\n\n#CyberSecurity #DevLife #InfoSec #TechHumor"

    raw_text = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt).text.strip()
    return raw_text.replace("**", "").replace("*", "")

def publish(caption, img_path):
    headers = {"Authorization": f"Bearer {LINKEDIN_TOKEN}", "X-Restli-Protocol-Version": "2.0.0", "LinkedIn-Version": "202601"}
    init_res = requests.post(LI_INIT_URL, headers=headers, json={"initializeUploadRequest": {"owner": ORG_URN}})
    init_res.raise_for_status()
    val = init_res.json()["value"]
    with open(img_path, "rb") as f:
        requests.put(val["uploadUrl"], data=f, headers={"Authorization": f"Bearer {LINKEDIN_TOKEN}"}).raise_for_status()
    payload = {
        "author": ORG_URN,
        "commentary": caption,
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED"},
        "content": {"media": {"title": "PentestApp Intelligence", "id": val["image"]}},
        "lifecycleState": "PUBLISHED"
    }
    res = requests.post(LI_POST_URL, headers=headers, json=payload)
    print("STATUS:", res.status_code, res.text)
    res.raise_for_status()

if __name__ == "__main__":
    if MODE == "meme":
        title, img = get_meme()
        text = write_post("meme", title or "Shipping straight to prod on Friday")
    elif MODE == "pitch":
        img = get_human_photo(funny=False)
        text = write_post("pitch")
    else:
        digest, img = get_news()
        text = write_post("news", digest)
    print("CAPTION:\n", text)
    publish(text, img)
