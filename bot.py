import os, json, random, asyncio, edge_tts
from gtts import gTTS
from google import genai
from topic_planner import ensure_500_topic_queue, get_models, QUEUE_FILE, PAGES_FILE

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

queue_data = ensure_500_topic_queue()
next_item = next((t for t in queue_data["topics"] if not t.get("done")), None)
if not next_item:
    raise RuntimeError("Topic queue refresh pending; will retry next slot.")

topic_num = next_item["id"]
badge = next_item["badge"]
subtopic = next_item["topic"]
print(f"0. Producing Video #{topic_num}/500 [{badge}]: {subtopic}", flush=True)

# Load discovered website pages if available
discovered_labels = []
if os.path.exists(PAGES_FILE):
    try:
        pages = json.load(open(PAGES_FILE, encoding="utf-8")).get("pages", [])
        discovered_labels = [p["label"] for p in pages[:8]]
    except Exception:
        pass

# All-in-One Platform 15-second spoken CTAs (Topics + Interactive Quizzes + Subscriptions + TCL + Interview Prep)
ALL_IN_ONE_CTAS = [
    "Everything you need to master ASIC physical design is in one platform at vlsiphysicaldesignocean dot com. Explore complete topic notes, interactive daily quizzes, real TCL scripts, and subscribe today for full interview access.",
    "Why search ten different sites when complete physical design topics, timed mock quizzes, ICC2 and Innovus scripts, and subscription learning paths are all on vlsiphysicaldesignocean dot com? Visit and subscribe today.",
    "Want to test yourself with real physical design quizzes, read step by step topic guides, and unlock full subscription resources? Head over to vlsiphysicaldesignocean dot com, your all in one VLSI learning platform.",
    "From floorplan to signoff topics, interactive practice quizzes, and full membership plans for serious VLSI engineers, everything is built into one platform at vlsiphysicaldesignocean dot com. Subscribe and start practicing today."
]
closing_cta = random.choice(ALL_IN_ONE_CTAS)

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are a senior ASIC Physical Design Engineer teaching real tapeout concepts to VLSI engineers & ECE freshers.
MANDATORY TOPIC (#{topic_num} of 500): [{badge}] {subtopic}

STRICT CONTENT RULES:
1. TEACHING BODY ONLY: Explain the exact physical design mechanism, real chip-level cause, and practical fix in Synopsys ICC2 / Cadence Innovus.
2. DO NOT include any website mention or outro inside "script" (we append the 15-second all-in-one platform CTA separately).
3. HOOK (0–3s): Start immediately with a sharp interview question or real tapeout failure scenario (no 'Hello engineers' or 'Welcome back').
4. LENGTH: Strictly 75 to 88 words (~30 seconds spoken) so that with our 15-second closing CTA, the total video is ~45 seconds. Short 7-to-10 word sentences.

Return ONLY valid JSON with keys:
- "title": crisp engineering Reel/Short title under 55 chars (no hashtags)
- "top_badge": "{badge}"
- "caption": 3-line technical summary + 6 VLSI hashtags + All-in-One Platform footer listing Topics, Interactive Quizzes & Subscriptions on https://vlsiphysicaldesignocean.com
- "video_keywords": list of 10 tech/microchip/circuit/data-center 2-word stock video queries
- "script": spoken English teaching script (75 to 88 words, zero outro)."""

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

teaching_body = pkg.get("script", "").strip()
if not teaching_body.endswith((".", "!", "?")):
    teaching_body += "."
pkg["script"] = f"{teaching_body} {closing_cta}"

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
