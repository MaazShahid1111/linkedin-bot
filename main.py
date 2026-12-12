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
BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

FEED_THN = "".join(["https://", "feeds.", "feedburner.", "com/TheHackersNews"])
FEED_BC = "".join(["https://", "www.", "bleepingcomputer.", "com/feed/"])
MEME_API_BASE = "".join(["https://", "meme-api.", "com/gimme/"])
PIXABAY_BASE = "".join(["https://", "pixabay.", "com/api/?key="])
LI_INIT_URL = "".join(["https://", "api.", "linkedin.", "com/rest/images?action=initializeUpload"])
LI_POST_URL = "".join(["https://", "api.", "linkedin.", "com/rest/posts"])

def extract_og_image(article_url):
    try:
        html = requests.get(article_url, headers=BROWSER_HEADERS, timeout=10).text
        match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
        if not match:
            match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.I)
        if match:
            img_url = match.group(1)
            img_bytes = requests.get(img_url, headers=BROWSER_HEADERS, timeout=10).content
            img = Image.open(BytesIO(img_bytes)).convert("RGB")
            if img.width >= 400 and img.height >= 250:
                img.save("post_image.jpg", quality=95)
                return "post_image.jpg"
    except Exception:
        pass
    return None

def get_real_human_photo(funny=False):
    if funny:
        query = random.choice([
            "stressed+programmer+computer",
            "funny+cat+laptop",
            "shocked+man+computer+screen",
            "frustrated+developer+office"
        ])
    else:
        query = random.choice([
            "software+engineer+laptop+office",
            "cybersecurity+analyst+monitors",
            "it+engineer+server+room",
            "developer+working+computer+desk"
        ])
    api_url = f"{PIXABAY_BASE}{PIXABAY_KEY}&q={query}&image_type=photo&orientation=horizontal&safesearch=true&per_page=20"
    r = requests.get(api_url, timeout=10).json()
    hits = r.get("hits", [])
    if not hits:
        fallback_url = f"{PIXABAY_BASE}{PIXABAY_KEY}&q=technology+office+team&image_type=photo&per_page=20"
        hits = requests.get(fallback_url, timeout=10).json().get("hits", [])
    img_url = random.choice(hits)["largeImageURL"]
    img_bytes = requests.get(img_url, timeout=10).content
    Image.open(BytesIO(img_bytes)).convert("RGB").save("post_image.jpg", quality=95)
    return "post_image.jpg"

def get_24h_news_with_image():
    articles = []
    for url in [FEED_THN, FEED_BC]:
        feed = feedparser.parse(url)
        for entry in feed.entries[:4]:
            articles.append({
                "title": entry.title,
                "link": entry.link,
                "summary": re.sub(r"<[^>]+>", "", entry.summary)[:260]
            })
    random.shuffle(articles)

    chosen_img = None
    lead_article = None
    other_articles = []
    for art in articles:
        if not chosen_img:
            img = extract_og_image(art["link"])
            if img:
                chosen_img = img
                lead_article = art
                continue
        other_articles.append(art)

    ordered = ([lead_article] if lead_article else []) + other_articles
    if not chosen_img:
        chosen_img = get_real_human_photo(funny=False)

    news_digest = "\n".join([f"Story {i+1}: {a['title']} — {a['summary']}" for i, a in enumerate(ordered[:3])])
    return news_digest, chosen_img

def get_reddit_meme():
    subreddits = ["cybersecuritymemes", "ProgrammerHumor"]
    random.shuffle(subreddits)
    for sub in subreddits:
        try:
            r = requests.get(f"{MEME_API_BASE}{sub}/5", timeout=10).json()
            for post in r.get("memes", []):
                img_url = post.get("url", "")
                if img_url.endswith((".jpg", ".jpeg", ".png")) and not post.get("nsfw"):
                    img_bytes = requests.get(img_url, timeout=10).content
                    Image.open(BytesIO(img_bytes)).convert("RGB").save("post_image.jpg", quality=95)
                    return post.get("title", "Developer security life"), "post_image.jpg"
        except Exception:
            continue
    return None, get_real_human_photo(funny=True)

def write_human_post(mode, context_text=""):
    base_rules = """
    WRITING STYLE (CRITICAL):
    - Write like a sharp, seasoned offensive security engineer talking to founders and CTOs—NEVER sound like generic AI ("In today's digital landscape", "Let's dive in", or buzzword fluff).
    - Keep lines crisp (~10-12 words max per line) with clean spacing so it scans effortlessly on mobile.
    - Spell every group name, library, and CVE ID accurately from the source text.
    - Include 3-4 relevant hashtags at the very bottom.
    """

    if mode == "news":
        prompt = f"""
        Write a sharp daily cybersecurity briefing based on these 3 real stories from the last 24 hours (Story 1 MUST be covered first because the attached image is from Story 1):
        {context_text}

        {base_rules}
        EXACT STRUCTURE TO FOLLOW:
        Line 1: A bold, scroll-stopping 1-line hook about the last 24 hours in cyber (e.g., "3 major security incidents hit production systems in the last 24 hours:").
        [blank line]
        1. [Story 1 headline in 8-10 punchy words]
        [1 short sentence explaining what got breached/exposed and the real impact]
        [blank line]
        2. [Story 2 headline in 8-10 punchy words]
        [1 short sentence explaining the vulnerability or impact]
        [blank line]
        3. [Story 3 headline in 8-10 punchy words]
        [1 short sentence explaining the impact]
        [blank line]
        Stay updated on daily cyber threats and tech shifts — follow PentestApp.
        [blank line]
        #CyberSecurity #InfoSec #ThreatIntel #CISO
        """
    elif mode == "pitch":
        prompt = f"""
        Write an authoritative, high-value LinkedIn post teaching founders/CTOs about a real offensive security blind spot (such as forgotten staging subdomains, exposed APIs, misconfigured cloud storage, or unverified CVEs).
        Context: {context_text}

        {base_rules}
        - Start with a 1-line scroll-stopping hook.
        - Give 80% pure, actionable technical insight in 4-5 short, spaced lines so they trust our expertise.
        - In the final 2 lines, naturally explain how our NexusZero 2.7 engine at pentestapp.tech continuously maps external assets and verifies real vulnerabilities without false positives—and invite them to run a free baseline check on their domain.
        """
    else:
        prompt = f"""
        Write a genuinely funny, relatable LinkedIn caption reacting to this tech/cybersecurity meme: "{context_text}"

        RULES:
        - Write like a witty security engineer joking with devs and CTOs.
        - Use 2 to 3 expressive emojis naturally (like 😅, 💀, 🤦‍♂️, 🔥) to match the humor.
        - Keep it to 3-4 punchy lines total.
        - End with: "Stay updated on daily cyber threats — follow PentestApp. 🛡️" before 3-4 hashtags.
        """

    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )
    return res.text.strip()

def post_to_linkedin(caption, image_path):
    headers = {
        "Authorization": f"Bearer {LINKEDIN_TOKEN}",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": "202601"
    }

    init_res = requests.post(
        LI_INIT_URL,
        headers=headers,
        json={"initializeUploadRequest": {"owner": ORG_URN}}
    )
    if init_res.status_code != 200:
        print("INIT UPLOAD ERROR:", init_res.status_code, init_res.text)
        init_res.raise_for_status()

    init_data = init_res.json()
    upload_url = init_data["value"]["uploadUrl"]
    image_urn = init_data["value"]["image"]

    with open(image_path, "rb") as f:
        put_res = requests.put(upload_url, data=f, headers={"Authorization": f"Bearer {LINKEDIN_TOKEN}"})
        if put_res.status_code not in (200, 201):
            print("IMAGE BINARY UPLOAD ERROR:", put_res.status_code, put_res.text)
            put_res.raise_for_status()

    post_payload = {
        "author": ORG_URN,
        "commentary": caption,
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED"},
        "content": {"media": {"title": "PentestApp Intelligence", "id": image_urn}},
        "lifecycleState": "PUBLISHED"
    }
    res = requests.post(LI_POST_URL, headers=headers, json=post_payload)
    print("LINKEDIN POST RESPONSE:", res.status_code, res.text)
    res.raise_for_status()

if __name__ == "__main__":
    if MODE == "meme":
        meme_title, img_file = get_reddit_meme()
        caption = write_human_post("meme", context_text=meme_title or "Shipping straight to production on Friday")
    elif MODE == "pitch":
        news_digest, _ = get_24h_news_with_image()
        img_file = get_real_human_photo(funny=False)
        caption = write_human_post("pitch", context_text=news_digest)
    else:
        news_digest, img_file = get_24h_news_with_image()
        caption = write_human_post("news", context_text=news_digest)

    print("GENERATED CAPTION:\n", caption)
    post_to_linkedin(caption, img_file)
