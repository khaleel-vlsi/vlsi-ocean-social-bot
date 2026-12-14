import os, json, random, asyncio, edge_tts
from gtts import gTTS
from google import genai
from topic_planner import ensure_500_topic_queue, get_models, QUEUE_FILE

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

queue_data = ensure_500_topic_queue()
next_item = next((t for t in queue_data["topics"] if not t.get("done")), None)
if not next_item:
    raise RuntimeError("Topic queue refresh pending; will retry next slot.")

topic_num = next_item["id"]
badge = next_item["badge"]
subtopic = next_item["topic"]
print(f"0. Producing Video #{topic_num}/500 [{badge}]: {subtopic}", flush=True)

# 15-second closing spoken CTAs highlighting your 59 modules, quizzes, flow roadmap, and plans
PLATFORM_CTAS = [
    "Want the complete 59 module physical design path, interactive flow roadmap, module quizzes, and recorded EDA tool classes? Visit vlsiphysicaldesignocean dot com, start with eight free modules, and subscribe today.",
    "Master RTL to GDSII in one place at vlsiphysicaldesignocean dot com. Practice module wise quizzes, explore real ICC2 and Innovus scripts, check the interactive roadmap, and unlock full access starting at 499 rupees.",
    "Preparing for semiconductor interviews? Head to vlsiphysicaldesignocean dot com for 59 structured modules, timed MCQ quizzes, resume guides, and affordable subscription plans built for VLSI engineers.",
    "Everything from basic CMOS to physical signoff, recorded video lectures, interactive quizzes, and TCL automation guides is waiting on vlsiphysicaldesignocean dot com. Explore the free modules and subscribe today."
]
closing_cta = random.choice(PLATFORM_CTAS)

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are a senior ASIC Physical Design Engineer teaching real tapeout concepts to VLSI students and engineers.
MANDATORY TOPIC (#{topic_num} of 500): [{badge}] {subtopic}

RULES:
1. TEACHING BODY ONLY: Explain the exact physical design mechanism, real chip cause, and practical fix.
2. DO NOT include any website mention or outro inside "script" (we append the 15-second platform outro separately).
3. HOOK (0–3s): Start immediately with a sharp interview question or real tapeout issue (no greetings).
4. LENGTH: Strictly 75 to 88 words (~30 seconds spoken) so the total video with outro is ~45 seconds. Short 7-to-10 word sentences.

Return ONLY valid JSON with keys:
- "title": crisp engineering title under 55 chars (no hashtags)
- "top_badge": "{badge}"
- "caption": 3-line technical summary + 6 VLSI hashtags + footer highlighting your 59 modules, interactive flow roadmap, module quizzes, and subscription plans at https://vlsiphysicaldesignocean.com
- "video_keywords": list of 10 microchip/circuit/server/engineering 2-word stock video queries
- "script": spoken English teaching script (75 to 88 words, zero outro)."""

pkg = None
for m_name in get_models(client):
    try:
        raw = client.models.generate_content(model=m_name, contents=prompt).text
        pkg = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        print("1. Generated script using:", m_name, "->", pkg.get("title"), flush=True)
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
