import os, time, json, random, asyncio, edge_tts
from gtts import gTTS
from google import genai
from topic_planner import ensure_500_topic_queue, get_models, QUEUE_FILE

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

# 1. Load 500-Topic Queue (auto-generates 500 fresh topics when empty or all 500 are done)
queue_data = ensure_500_topic_queue()
next_item = next((t for t in queue_data["topics"] if not t.get("done")), None)
if not next_item:
    raise RuntimeError("Topic queue refresh pending; will retry next slot.")

topic_num = next_item["id"]
badge = next_item["badge"]
subtopic = next_item["topic"]
print(f"0. Producing Video #{topic_num}/500 [{badge}]: {subtopic}", flush=True)

# Varied, natural 12-to-15 second closing CTAs so the ending never sounds robotic
CLOSING_CTAS = [
    "Want the complete step by step notes, real ICC2 and Innovus TCL scripts, and interview questions on this exact topic? Visit vlsiphysicaldesignocean dot com right now and level up your physical design career.",
    "Everything you need to master ASIC physical design, from timing equations to signoff checklists and mock tests, is waiting for you on vlsiphysicaldesignocean dot com. Go through it today.",
    "If you are preparing for physical design interviews at top semiconductor companies, check out the full study guides and TCL automation scripts on vlsiphysicaldesignocean dot com.",
    "For deep dive physical design notes, floorplan to signoff flows, and real tapeout interview questions, head over to vlsiphysicaldesignocean dot com and explore the full library."
]
closing_cta = random.choice(CLOSING_CTAS)

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are a senior ASIC Physical Design Engineer teaching real tapeout concepts to VLSI engineers & ECE freshers.
MANDATORY TOPIC (#{topic_num} of 500): [{badge}] {subtopic}

STRICT CONTENT RULES:
1. TEACHING BODY ONLY: Explain the exact physical design mechanism, real chip-level cause, and practical fix in Synopsys ICC2 / Cadence Innovus.
2. DO NOT include any website mention or outro inside "script" (we append the 15-second website outro separately).
3. HOOK (0–3s): Start immediately with a sharp interview question or real tapeout failure scenario (no 'Hello engineers' or 'Welcome back').
4. LENGTH: Strictly 75 to 90 words (~30 seconds spoken) so that with our 15-second closing CTA, the total video is 42 to 45 seconds. Short 7-to-10 word sentences.

Return ONLY valid JSON with keys:
- "title": crisp engineering Reel/Short title under 55 chars (no hashtags)
- "top_badge": "{badge}"
- "caption": 3-line technical summary + 6 VLSI hashtags + footer: "Full PD Notes, TCL Scripts & Mock Tests: https://vlsiphysicaldesignocean.com"
- "video_keywords": list of 10 tech/microchip/circuit/data-center 2-word stock video queries
- "script": spoken English teaching script (75 to 90 words, zero outro)."""

pkg = None
for m_name in get_models(client):
    try:
        raw = client.models.generate_content(model=m_name, contents=prompt).text
        pkg = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        print("1. Generated unique PD script using:", m_name, "->", pkg.get("title"), flush=True)
        break
    except Exception:
        continue

if not pkg:
    raise RuntimeError("Gemini busy; will retry next scheduled slot.")

# Combine 30s pure engineering teaching + 15s website closing CTA
teaching_body = pkg.get("script", "").strip()
if not teaching_body.endswith((".", "!", "?")):
    teaching_body += "."
pkg["script"] = f"{teaching_body} {closing_cta}"

# Mark topic #N as completed in vlsi_500_topics.json so it never repeats
next_item["done"] = True
next_item["title"] = pkg.get("title", subtopic)
json.dump(queue_data, open(QUEUE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

with open("vlsi_history.txt", "a", encoding="utf-8") as hf:
    hf.write(f"#{topic_num}/500 | {badge} | {pkg.get('title', subtopic)}\n")

json.dump(pkg, open("video_meta.json", "w", encoding="utf-8"), ensure_ascii=False)

async def try_tts(txt, voice="en-US-AndrewNeural"):
    comm = edge_tts.Communicate(txt, voice, rate="+3%")
    with open("voice.mp3", "wb") as f:
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                f.write(ch.get("data"))

try:
    asyncio.run(try_tts(pkg["script"]))
except Exception:
    gTTS(text=pkg["script"], lang="en").save("voice.mp3")
