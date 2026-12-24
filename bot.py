import os, json, asyncio, requests, edge_tts
from gtts import gTTS
import numpy as np
from scipy.io.wavfile import write as write_wav
from moviepy.editor import AudioFileClip

PIXABAY_API_KEY = os.environ["PIXABAY_API_KEY"]

print("0. Producing Promo Reel: Christmas & New Year 35% OFF Offer", flush=True)

# Exact 30-second Indian English voiceover script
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
    "👉 Grab the offer: https://vlsiphysicaldesignocean.com"
    "#VLSI #PhysicalDesign #ASIC #Semiconductor #VLSIJobs #ChipDesign #STA #PnR #EngineeringIndia"
)

pkg = {
    "title": "35% OFF VLSI Physical Design Ocean | New Year 2027 Offer",
    "top_badge": "🎄 35% OFF • 24 DEC – 3 JAN",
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
    # Structured timeline & end-card data for render.py
    "timed_captions": [
        {"start": 0.0, "end": 4.0, "text": "Preparing for a VLSI interview in 2027?"},
        {"start": 4.0, "end": 9.0, "text": "35% OFF India Plans!\nVLSI Physical Design Ocean", "highlight": "35% OFF"},
        {"start": 9.0, "end": 17.0, "text": "59+ Structured Modules:\nFloorplanning • CTS • Routing • STA • Signoff"},
        {"start": 17.0, "end": 23.0, "text": "✔ Quizzes & Interview Prep\n✔ Earn Certification\n✔ Build Your Resume with AI"},
        {"start": 23.0, "end": 30.0, "text": "Plans start at ₹324 • Ends Jan 3, 11:59 PM IST\https://nvlsiphysicaldesignocean.com"}
    ],
    "end_card": {
        "dates": "24 Dec 2026 to 3 Jan 2027 (Ends 11:59 PM IST)",
        "note": "New subscriptions & extensions or upgrades qualify",
        "plans": [
            {"duration": "1 Month", "offer": "₹324", "original": "₹499"},
            {"duration": "2 Months", "offer": "₹519", "original": "₹799"},
            {"duration": "3 Months", "offer": "₹649", "original": "₹999"},
            {"duration": "6 Months", "offer": "₹974", "original": "₹1,499"},
            {"duration": "12 Months", "offer": "₹1,169", "original": "₹1,799"}
        ],
        "cta": "Don’t miss this offer",
        "url": "https://vlsiphysicaldesignocean.com"
    }
}

with open("vlsi_history.txt", "a", encoding="utf-8") as hf:
    hf.write(f"PROMO | Christmas & NY 2027 Offer | {pkg['title']}\n")

json.dump(pkg, open("video_meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# Generate natural Indian English voiceover
async def try_tts(txt, voice="en-IN-PrabhatNeural"):
    comm = edge_tts.Communicate(txt, voice, rate="+5%")
    with open("voice.mp3", "wb") as f:
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                f.write(ch.get("data"))

try:
    asyncio.run(try_tts(pkg["script"]))
except Exception:
    gTTS(text=pkg["script"], lang="en", tld="co.in").save("voice.mp3")

va = AudioFileClip("voice.mp3")
target_duration = min(va.duration, 30.0)
va.close()

# Upbeat energetic background synth pulse
sr = 22050
t = np.linspace(0, target_duration, int(sr * target_duration), endpoint=False)
pulse = 0.5 + 0.5 * np.sin(2 * np.pi * 2.5 * t)
pad = (
    np.sin(2 * np.pi * 130.81 * t)
    + 0.5 * np.sin(2 * np.pi * 196.00 * t)
    + 0.35 * np.sin(2 * np.pi * 261.63 * t) * pulse
)
wave = pad / (np.max(np.abs(pad)) or 1.0)
write_wav("bgm_ready.wav", sr, np.int16(wave * 0.14 * 32767))

total_vid_time, clip_count = 0.0, 0
vid_api = "https://pixabay.com"
keywords = pkg.get("video_keywords", [])

for kw in keywords:
    if total_vid_time >= target_duration + 6.0:
        break
    try:
        res = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=5), timeout=15).json()
        for v in res.get("hits", []):
            if total_vid_time >= target_duration + 6.0:
                break
            vids = v.get("videos", {})
            v_url = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
            if not v_url:
                continue
            with open(f"clip_{clip_count}.mp4", "wb") as f:
                f.write(requests.get(v_url, timeout=20).content)
            total_vid_time += min(float(v.get("duration", 3.0)), 3.0)
            clip_count += 1
    except Exception:
        continue

print(f"2. Generated Indian English voiceover ({target_duration:.1f}s), bgm_ready.wav & {clip_count} clips!", flush=True)
