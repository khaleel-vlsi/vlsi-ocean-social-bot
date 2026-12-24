import os, json, random, asyncio, requests, edge_tts
from datetime import datetime, timezone, timedelta
from urllib.parse import urlunparse
from gtts import gTTS
import numpy as np
from scipy.io.wavfile import write as write_wav
from moviepy.editor import AudioFileClip
from google import genai
from topic_planner import ensure_500_topic_queue, get_models, QUEUE_FILE

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_API_KEY = os.environ["PIXABAY_API_KEY"]

def make_url(host, path=""):
    return urlunparse(("https", host, path, "", "", ""))

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
PROMO_ID = "PROMO_NY2027_35OFF"
promo_deadline = datetime(2027, 1, 3, 23, 59, tzinfo=IST)

DOMAIN = "vlsiphysicaldesignocean" + ".com"
SITE_URL = make_url(DOMAIN)
DASHBOARD_TEXT = DOMAIN + "/dashboard"
DASHBOARD_URL = make_url(DOMAIN, "/dashboard")

history_text = open("vlsi_history.txt", encoding="utf-8").read() if os.path.exists("vlsi_history.txt") else ""
run_promo = (PROMO_ID not in history_text) and (now_ist <= promo_deadline)

if run_promo:
    print("0. Producing One-Time Promo Reel: Christmas & New Year 35% OFF Offer", flush=True)
    vo_text = (
        "Preparing for a VLSI interview in 2027? "
        "Get 35% off India plans at VLSI Physical Design Ocean! "
        "Explore 59-plus structured modules, from Floorplanning and CTS to Routing, STA and Signoff. "
        "Practice with quizzes and interview prep, earn certification, and build your resume with AI. "
        "Plans start at 324 rupees. New subscriptions and extensions or upgrades qualify. "
        "Offer ends January 3 at 11:59 PM IST. Visit the dashboard today."
    )
    cap_text = (
        "🎄✨ Christmas & New Year Offer — 35% OFF India Plans at VLSI Physical Design Ocean!\n"
        "Master 59+ modules (Floorplanning, CTS, Routing, STA & Signoff), practice quizzes, earn certification & build your resume with AI.\n"
        "📅 Offer Valid: 24 Dec 2026 – 3 Jan 2027 (11:59 PM IST)\n"
        f"👉 Grab the offer: {DASHBOARD_URL}\n\n"
        "#VLSI #PhysicalDesign #ASIC #Semiconductor #VLSIJobs #ChipDesign #STA #PnR #EngineeringIndia"
    )
    pkg = {
        "is_promo": True,
        "title": "35% OFF VLSI Physical Design Ocean | New Year 2027 Offer",
        "top_badge": "35% OFF • 24 DEC – 3 JAN",
        "script": vo_text,
        "caption": cap_text,
        "ig_caption": cap_text,
        "linkedin_post": cap_text,
        "yt_description": cap_text,
        "tags": ["VLSI", "Physical Design", "ASIC", "STA", "PnR", "Semiconductor", "ICC2", "Innovus", "VLSI Interview"],
        "video_keywords": ["microchip circuit", "christmas lights", "circuit board", "new year fireworks", "processor chip"],
        "timed_captions": [
            {"start": 0.0, "end": 4.0, "text": "Preparing for a VLSI interview in 2027?"},
            {"start": 4.0, "end": 9.0, "text": "35% OFF India Plans!\nVLSI Physical Design Ocean", "highlight": "35% OFF"},
            {"start": 9.0, "end": 17.0, "text": "59+ Structured Modules:\nFloorplanning • CTS • Routing • STA • Signoff"},
            {"start": 17.0, "end": 23.0, "text": "✔ Quizzes & Interview Prep\n✔ Earn Certification\n✔ Build Your Resume with AI"},
            {"start": 23.0, "end": 30.0, "text": "Plans start at ₹324 • Ends Jan 3, 11:59 PM IST\n" + DASHBOARD_TEXT}
        ],
        "end_card": {
            "dates": "24 Dec 2026 to 3 Jan 2027",
            "note": "New subscriptions & extensions or upgrades qualify",
            "plans": [
                {"duration": "1 Month", "offer": "₹324", "original": "₹499"},
                {"duration": "2 Months", "offer": "₹519", "original": "₹799"},
                {"duration": "3 Months", "offer": "₹649", "original": "₹999"},
                {"duration": "6 Months", "offer": "₹974", "original": "₹1,499"},
                {"duration": "12 Months", "offer": "₹1,169", "original": "₹1,799"}
            ],
            "cta": "Don’t miss this offer",
            "url": DASHBOARD_TEXT
        }
    }
    with open("vlsi_history.txt", "a", encoding="utf-8") as hf:
        hf.write(f"{PROMO_ID} | {pkg['title']}\n")
else:
    queue_data = ensure_500_topic_queue()
    next_item = next((t for t in queue_data["topics"] if not t.get("done")), None)
    if not next_item:
        raise RuntimeError("Topic queue refresh pending; will retry next slot.")
    topic_num, badge, subtopic = next_item["id"], next_item["badge"], next_item["topic"]
    print(f"0. Producing Video #{topic_num}/500 [{badge}]: {subtopic}", flush=True)
    closing_cta = random.choice([
        "Want the complete 59 module physical design path, interactive flow roadmap, module quizzes, and recorded EDA tool classes? Visit vlsiphysicaldesignocean dot com, start with eight free modules, and subscribe today.",
        "Master RTL to GDSII in one place at vlsiphysicaldesignocean dot com. Practice module wise quizzes, explore real ICC2 and Innovus scripts, check the interactive roadmap, and unlock full access starting at 499 rupees."
    ])
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Senior ASIC Physical Design Engineer teaching topic #{topic_num}/500: [{badge}] {subtopic}. "
        "Explain the exact physical design mechanism, real chip cause, and practical fix in 75-88 words with zero outro. "
        f"Return ONLY valid JSON with keys: title, top_badge ('{badge}'), caption (with {SITE_URL}), tags (list of 10), video_keywords (list of 8), script."
    )
    pkg = None
    fence = chr(96) * 3
    for m_name in get_models(client):
        try:
            raw = client.models.generate_content(model=m_name, contents=prompt).text.strip()
            raw = raw.removeprefix(fence + "json").removesuffix(fence).strip()
            pkg = json.loads(raw)
            break
        except Exception:
            continue
    if not pkg:
        raise RuntimeError("Gemini busy; will retry next scheduled slot.")
    body = pkg.get("script", "").strip().rstrip(".") + "."
    pkg["script"] = f"{body} {closing_cta}"
    pkg["is_promo"] = False
    base_cap = pkg.get("caption", f"{pkg.get('title', subtopic)}\n\nExplore 59+ VLSI Modules: {SITE_URL}")
    pkg["ig_caption"] = pkg["linkedin_post"] = pkg["yt_description"] = base_cap
    pkg.setdefault("tags", ["VLSI", "Physical Design", "ASIC", "STA", "PnR"])
    next_item["done"] = True
    next_item["title"] = pkg.get("title", subtopic)
    json.dump(queue_data, open(QUEUE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open("vlsi_history.txt", "a", encoding="utf-8") as hf:
        hf.write(f"#{topic_num}/500 | {badge} | {pkg.get('title', subtopic)}\n")

json.dump(pkg, open("video_meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

async def try_tts(txt, voice="en-IN-PrabhatNeural"):
    comm = edge_tts.Communicate(txt, voice, rate="+4%")
    with open("voice.mp3", "wb") as f:
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                f.write(ch.get("data"))

try:
    asyncio.run(try_tts(pkg["script"]))
except Exception:
    gTTS(text=pkg["script"], lang="en", tld="co.in").save("voice.mp3")

va = AudioFileClip("voice.mp3")
target_duration = min(va.duration, 30.0 if run_promo else 58.0)
va.close()

sr = 22050
t = np.linspace(0, target_duration, int(sr * target_duration), endpoint=False)
pulse = 0.5 + 0.5 * np.sin(2 * np.pi * (2.5 if run_promo else 2.0) * t)
pad = np.sin(2 * np.pi * 130.81 * t) + 0.5 * np.sin(2 * np.pi * 196.00 * t) + 0.35 * np.sin(2 * np.pi * 261.63 * t) * pulse
write_wav("bgm_ready.wav", sr, np.int16((pad / (np.max(np.abs(pad)) or 1.0)) * 0.14 * 32767))

total_vid_time, clip_count = 0.0, 0
vid_api = make_url("pixabay.com", "/api/videos/")
for kw in list(pkg.get("video_keywords") or []) + ["microchip circuit", "server room"]:
    if total_vid_time >= target_duration + 6.0:
        break
    try:
        res = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=5), timeout=15).json()
        for v in res.get("hits") or []:
            if total_vid_time >= target_duration + 6.0:
                break
            vids = v.get("videos") or {}
            v_url = (vids.get("medium") or {}).get("url") or (vids.get("small") or {}).get("url")
            if v_url:
                open(f"clip_{clip_count}.mp4", "wb").write(requests.get(v_url, timeout=20).content)
                total_vid_time += min(float(v.get("duration", 3.0)), 3.0)
                clip_count += 1
    except Exception:
        continue

print(f"2. Generated Indian English voiceover ({target_duration:.1f}s), bgm_ready.wav & {clip_count} clips!", flush=True)
