import os, time, json, random, asyncio, requests, edge_tts
from gtts import gTTS
import numpy as np
from scipy.io.wavfile import write as write_wav
from google import genai
from moviepy.editor import AudioFileClip

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "")

past_lines = [l.strip() for l in open("history.txt", encoding="utf-8").readlines() if l.strip()] if os.path.exists("history.txt") else []
past_topics = "\n".join(past_lines[-30:])

# 6 High-Value Educational Pillars rotating across all features of vlsiphysicaldesignocean.com
pillars = [
    ("STA TIMING FORMULA & SETUP/HOLD INTERVIEW QUESTION", "Test your timing speed on the free STA Quiz Engine at vlsiphysicaldesignocean.com"),
    ("SYNOPSYS ICC2 / CADENCE INNOVUS FLOORPLAN & SANITY CHECKS", "Grab the complete LEF, DEF, and SDC sanity checklist inside Modules 1 to 8 free on vlsiphysicaldesignocean.com"),
    ("REAL SEMICONDUCTOR INTERVIEW QUESTION (WIPRO / TESSOLVE / SYNOPSYS STYLE)", "Practice 59 RTL-to-GDSII interview modules and mock tests at vlsiphysicaldesignocean.com"),
    ("3-LINE INDUSTRIAL TCL AUTOMATION SCRIPT FOR PHYSICAL DESIGN", "Copy ready-to-use tapeout TCL scripts inside vlsiphysicaldesignocean.com"),
    ("CLOCK TREE SYNTHESIS (CTS), NDR SHIELDING & IR DROP EXPLAINED", "Explore our visual Interactive RTL-to-GDSII Flow Graph free at vlsiphysicaldesignocean.com"),
    ("ECE FRESHER ROADMAP TO PHYSICAL DESIGN ENGINEER (WITHOUT 2 LAKH COACHING)", "Start Modules 1 to 8 completely free today at vlsiphysicaldesignocean.com")
]
chosen_pillar, soft_cta = pillars[len(past_lines) % len(pillars)]

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are a senior ASIC Physical Design Engineer creating an educational 45-second micro-lesson for VLSI Physical Design Ocean (vlsiphysicaldesignocean.com).
MANDATORY TOPIC PILLAR: {chosen_pillar}
SOFT ENDING BRIDGE TO USE NATURALLY IN THE FINAL SENTENCE: "{soft_cta}"
Never repeat anything from: {past_topics}

STRICT VALUE-FIRST RULES (85% PURE TEACHING + 15% SOFT CTA):
1. FIRST 3 SECONDS: Start immediately with a sharp real-world VLSI interview question or EDA tool trap (e.g., "Why does Hold Violation NOT depend on clock frequency, while Setup Violation does?").
2. SECONDS 4 TO 38 (85% PURE TEACHING): Teach the exact physical reason clearly in simple engineering English so ECE graduates and PD engineers save and share the video.
3. FINAL 6 SECONDS (15% SOFT WEBSITE BRIDGE): Smoothly end with: "{soft_cta}."
4. Length: 115 to 125 words (strictly 43 to 48 seconds). Crisp short sentences. NO headings, NO brackets, NO emojis in "script".

Return ONLY valid JSON with these exact keys:
- "title": high-CTR VLSI engineering title under 55 characters (do NOT include #Shorts)
- "top_badge": 2 to 3 ALL-CAPS words for top cyan header bar (e.g. "STA INTERVIEW Q&A", "ICC2 / INNOVUS TIP", "VLSI TCL SCRIPT", "PD FLOW DECODED")
- "ig_caption": engaging Instagram Reels caption teaching the concept in 3 bullet points + soft CTA to vlsiphysicaldesignocean.com + 12 VLSI/semiconductor hashtags
- "linkedin_post": authoritative LinkedIn engineering post (hook + 4 technical takeaway bullets + soft link to https://vlsiphysicaldesignocean.com + 6 hashtags)
- "tags": list of 10 VLSI Physical Design, STA, PnR, ICC2, Innovus & Semiconductor SEO tags
- "video_keywords": list of 8 clean technology/hardware 2-word Pixabay video search queries (e.g. "microchip circuit", "motherboard processor", "data server", "coding screen", "robotic engineering", "laser technology", "blueprint design", "fiber optic")
- "script": spoken engineering voiceover script following all rules above."""

pkg = None
for m in client.models.list():
    if "gemini" in m.name and "flash" in m.name and "image" not in m.name and "audio" not in m.name:
        try:
            raw = client.models.generate_content(model=m.name, contents=prompt).text
            pkg = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
            break
        except Exception:
            continue

if not pkg:
    raise RuntimeError("Gemini busy; will retry next scheduled run.")

final_title = (pkg.get("title", "VLSI Physical Design Tip") + " #Shorts")[:95]
meta_out = dict(
    title=final_title,
    top_badge=pkg.get("top_badge", "VLSI INTERVIEW Q&A"),
    ig_caption=pkg.get("ig_caption", ""),
    linkedin_post=pkg.get("linkedin_post", ""),
    tags=pkg.get("tags", []),
    script=pkg.get("script", "")
)
json.dump(meta_out, open("video_meta.json", "w", encoding="utf-8"))

async def try_edge_tts(script_text, voice_name):
    communicate = edge_tts.Communicate(script_text, voice_name, rate="+2%")
    with open("voice.mp3", "wb") as f:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                f.write(chunk.get("data"))

script_text = pkg.get("script", "")
audio_ok = False
for v_name in ["en-US-AndrewNeural", "en-US-ChristopherNeural", "en-IN-PrabhatNeural"]:
    for attempt in range(2):
        try:
            asyncio.run(try_edge_tts(script_text, v_name))
            if os.path.exists("voice.mp3") and os.path.getsize("voice.mp3") > 10000:
                print(f"1. Generated engineering voiceover with {v_name}", flush=True)
                audio_ok = True
                break
        except Exception:
            time.sleep(3)
    if audio_ok:
        break

if not audio_ok:
    gTTS(text=script_text, lang="en").save("voice.mp3")

va = AudioFileClip("voice.mp3")
target_duration = min(va.duration, 52.0)
va.close()

def generate_tech_bgm(duration_sec, filename="bgm_ready.wav"):
    sr = 22050
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    notes = [110.0, 130.81, 146.83, 164.81, 196.0, 164.81, 146.83, 130.81]
    step_len = 0.375
    wave = np.zeros_like(t)
    sub = 0.45 * np.sin(2 * np.pi * 55.0 * t)
    for i, start in enumerate(np.arange(0, duration_sec, step_len)):
        mask = (t >= start) & (t < start + step_len)
        lt = t[mask] - start
        freq = notes[i % len(notes)]
        pluck = np.exp(-lt * 6.5) * (np.sin(2 * np.pi * freq * lt) + 0.3 * np.sin(4 * np.pi * freq * lt))
        wave[mask] = sub[mask] + pluck
    peak = np.max(np.abs(wave)) or 1.0
    write_wav(filename, sr, np.int16((wave / peak) * 0.16 * 32767))

generate_tech_bgm(target_duration)

clip_count = 0
keywords = pkg.get("video_keywords", []) + ["microchip", "motherboard", "technology", "coding", "server", "circuit"]
if PIXABAY_API_KEY:
    vid_api = "/".join(["https:/", "pixabay.com", "api", "videos"]) + "/"
    for kw in keywords:
        if clip_count >= 14:
            break
        try:
            r = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=5), timeout=15)
            if r.status_code == 200:
                for v in r.json().get("hits", []):
                    if clip_count >= 14:
                        break
                    vids = v.get("videos", {})
                    v_url = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
                    if v_url:
                        v_file = f"clip_{clip_count}.mp4"
                        with open(v_file, "wb") as f:
                            f.write(requests.get(v_url, timeout=20).content)
                        clip_count += 1
        except Exception:
            continue
print(f"2. Downloaded {clip_count} HD silicon & engineering clips!", flush=True)
