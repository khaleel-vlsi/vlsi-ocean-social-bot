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

def build_promo_pkg():
    voiceover_script = (
        "Preparing for a VLSI interview in 2027? "
        "Get 35% off India plans at VLSI Physical Design Ocean! "
        "Explore 59-plus structured modules, from Floorplanning and CTS to Routing, STA and Signoff. "
        "Practice with quizzes and interview prep, earn certification, and build your resume with AI. "
        "Plans start at 324 rupees. New subscriptions and extensions or upgrades qualify. "
        "Offer ends January 3 at 11:59 PM IST. Visit the dashboard today."
    )
    promo_caption = (
        "🎄✨ Christmas & New Year Offer — 35% OFF India Plans at VLSI Physical Design Ocean!\n"
        "Master 59+ modules (Floorplanning, CTS, Routing, STA & Signoff), practice quizzes, earn certification & build your resume with AI.\n"
        "📅 Offer Valid: 24 Dec 2026 – 3 Jan 2027 (11:59 PM IST)\n"
        f"👉 Grab the offer: {DASHBOARD_URL}\n\n"
        "#VLSI #PhysicalDesign #ASIC #Semiconductor #VLSIJobs #ChipDesign #STA #PnR #EngineeringIndia"
    )
    return {
        "is_promo": True,
        "title": "35% OFF VLSI Physical Design Ocean | New Year 2027 Offer",
        "top_badge": "35% OFF • 24 DEC – 3 JAN",
        "script": voiceover_script,
        "caption": promo_caption,
        "ig_caption": promo_caption,
        "linkedin_post": promo_caption,
        "yt_description": promo_caption,
        "tags": [
            "VLSI", "Physical Design", "ASIC", "STA", "PnR",
            "Semiconductor", "ICC2", "Innovus", "VLSI Interview", "VLSI Course"
        ],
        "video_keywords": [
            "microchip circuit",
            "christmas lights",
            "circuit board",
            "new year fireworks",
            "processor chip",
            "data center"
        ],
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

def build_topic_pkg():
    queue_data = ensure_500_topic_queue()
    next_item = next((t for t in queue_data["topics"] if not t.get("done")), None)
    if not next_item:
        raise RuntimeError("Topic queue refresh pending; will retry next slot.")

    topic_num = next_item["id"]
    badge = next_item["badge"]
    subtopic = next_item["topic"]
    print(f"0. Producing Video #{topic_num}/500 [{badge}]: {subtopic}", flush=True)

    PLATFORM_CTAS = [
        "Want the complete 59 module physical design path, interactive flow roadmap, module quizzes, and recorded EDA tool classes? Visit vlsiphysicaldesignocean dot com, start with eight free modules, and subscribe today.",
        "Master RTL to GDSII in one place at vlsiphysicaldesignocean dot com. Practice module wise quizzes, explore real ICC2 and Innovus scripts, check the interactive roadmap, and unlock full access starting at 499 rupees.",
        "Preparing for semiconductor interviews? Head to vlsiphysicaldesignocean dot com for 59 structured modules, timed MCQ quizzes, resume guides, and affordable subscription plans built for VLSI engineers.",
        "Everything from basic CMOS to physical signoff, recorded video lectures, interactive quizzes, and TCL automation guides is waiting on vlsiphysicaldesignocean dot com. Explore the free modules and subscribe today."
    ]
    closing_cta = random.choice(PLATFORM_CTAS)

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"You are a senior ASIC Physical Design Engineer teaching real tapeout concepts to VLSI students and engineers.\n"
        f"MANDATORY TOPIC (#{topic_num} of 500): [{badge}] {subtopic}\n\n"
        "RULES:\n"
        "1. TEACHING BODY ONLY: Explain the exact physical design mechanism, real chip cause, and practical fix.\n"
        "2. DO NOT include any website mention or outro inside \"script\" (we append the 15-second platform outro separately).\n"
        "3. HOOK (0–3s): Start immediately with a sharp interview question or real tapeout issue (no greetings).\n"
        "4. LENGTH: Strictly 75 to 88 words (~30 seconds spoken) so the total video with outro is ~45 seconds. Short 7-to-10 word sentences.\n\n"
        "Return ONLY valid JSON with keys:\n"
        "- \"title\": crisp engineering title under 55 chars (no hashtags)\n"
        f"- \"top_badge\": \"{badge}\"\n"
        f"- \"caption\": 3-line technical summary + 6 VLSI hashtags + footer highlighting your 59 modules, interactive flow roadmap, module quizzes, and subscription plans at {SITE_URL}\n"
        "- \"tags\": list of 10 VLSI physical design SEO tags\n"
        "- \"video_keywords\": list of 10 microchip/circuit/server/engineering 2-word stock video queries\n"
        "- \"script\": spoken English teaching script (75 to 88 words, zero outro)."
    )

    pkg = None
    for m_name in get_models(client):
        try:
            raw = client.models.generate_content(model=m_name, contents=prompt).text
            cleaned = raw.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            pkg = json.loads(cleaned.strip())
            print("1. Generated script using:", m_name, "->", pkg.get("title"), flush=True)
            break
        except Exception:
            continue

    if not pkg:
        raise RuntimeError("Gemini busy; will retry next scheduled slot.")

    teaching_body = pkg.get("script", "").strip()
    if teaching_body.endswith((".", "!", "?")):
        teaching_body += "."
    pkg["script"] = f"{teaching_body} {closing_cta}"
    pkg["is_promo"] = False

    base_cap = pkg.get("caption", f"{pkg.get('title', subtopic)}\n\nExplore 59+ VLSI Physical Design Modules, Interactive Flow Graph, Module Quizzes & Affordable Plans: {SITE_URL}")
    pkg["ig_caption"] = base_cap
    pkg["linkedin_post"] = base_cap
    pkg["yt_description"] = base_cap
    pkg.setdefault("tags", ["VLSI", "Physical Design", "ASIC", "STA", "PnR", "Semiconductor", "ICC2", "Innovus"])

    next_item["done"] = True
    next_item["title"] = pkg.get("title", subtopic)
    json.dump(queue_data, open(QUEUE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    with open("vlsi_history.txt", "a", encoding="utf-8") as hf:
        hf.write(f"#{topic_num}/500 | {badge} | {pkg.get('title', subtopic)}\n")
    return pkg

async def try_tts(txt, voice="en-IN-PrabhatNeural"):
    comm = edge_tts.Communicate(txt, voice, rate="+4%")
    with open("voice.mp3", "wb") as f:
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                f.write(ch.get("data"))

def download_clips(keywords, target_duration):
    total_vid_time = 0.0
    clip_count = 0
    vid_api = make_url("pixabay.com", "/api/videos/")
    for kw in keywords:
        if total_vid_time >= target_duration + 6.0:
            break
        try:
            res = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=5), timeout=15).json()
            for v in res.get("hits") or list():
                if total_vid_time >= target_duration + 6.0:
                    break
                vids = v.get("videos") or dict()
                v_url = (vids.get("medium") or dict()).get("url") or (vids.get("small") or dict()).get("url")
                if not v_url:
                    continue
                with open(f"clip_{clip_count}.mp4", "wb") as f:
                    f.write(requests.get(v_url, timeout=20).content)
                total_vid_time += min(float(v.get("duration", 3.0)), 3.0)
                clip_count += 1
        except Exception:
            continue
    return clip_count

def main():
    history_text = open("vlsi_history.txt", encoding="utf-8").read() if os.path.exists("vlsi_history.txt") else ""
    run_promo = (PROMO_ID not in history_text) and (now_ist <= promo_deadline)

    if run_promo:
        print("0. Producing One-Time Promo Reel: Christmas & New Year 35% OFF Offer", flush=True)
