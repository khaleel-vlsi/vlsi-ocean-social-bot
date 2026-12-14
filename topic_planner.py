import os, re, json, requests
from datetime import datetime, timezone
from google import genai

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
QUEUE_FILE = "vlsi_500_topics.json"
PAGES_FILE = "website_pages.json"
ARCHIVE_FILE = "completed_500_archive.jsonl"

DOMAINS = [
    ("STA & TIMING", "Static Timing Analysis: Setup, Hold, Recovery, Removal, CRPR, OCV, AOCV, POCV, Path Groups, False/Multicycle Paths"),
    ("FLOORPLAN", "Floorplanning: Aspect Ratio, Utilization, Macro Placement, Flylines, Channel Width, Halo, Blockages, End-Cap & Well-Tap Cells"),
    ("POWER & IR", "Power Planning & Low Power: Power Stripes, Vias, Static/Dynamic IR Drop, Decaps, Electromigration, UPF, Power Switches, Isolation & Level Shifters"),
    ("PLACEMENT", "Placement & Optimization: Legalization, Congestion Maps, Pin Density, Cell Padding, Module Spreading, HFNS, Scan Chain Reordering"),
    ("CTS & CLOCKS", "Clock Tree Synthesis: Insertion Delay, Global/Local Skew, Useful Skew, NDR Rules, Shielding, Clock Gating (ICG), Propagated vs Ideal Clock"),
    ("ROUTING", "Global & Detail Routing: Track Assignment, Via Optimization, Crosstalk Glitch/Delay, Antenna Effect, Antenna Diodes, Jumper Metals"),
    ("SIGNOFF & DRC", "Physical Verification & Signoff: DRC, LVS, ERC, Metal Density Fill, Dummy Poly, ECO Flow (Freeze Silicon vs Non-Freeze), Spare Cells"),
    ("ICC2 & INNOVUS TCL", "Synopsys ICC2 & Cadence Innovus TCL Commands: get_cells, get_pins, report_timing, check_design, Sanity Checks & Floorplan/CTS Automation"),
    ("INTERVIEW Q&A", "VLSI Physical Design Interview Scenarios: Wipro, Tessolve, Synopsys, Cadence, Qualcomm & Intel Real Tapeout Debugging Questions"),
    ("ADVANCED NODES", "7nm / 5nm / 3nm FinFET & GAA Nodes: Double Patterning, Via Resistance, Fin Grid, Multi-Bit Flip-Flops (MBFF), DFM & Yield")
]

def crawl_website_structure():
    found_topics = []
    found_pages = []
    headers = {"User-Agent": "VLSIOceanPlanner/1.0"}
    base_url = "https://" + "vlsiphysicaldesignocean.com"

    for url in [base_url, f"{base_url}/sitemap.xml", f"{base_url}/sitemap_index.xml"]:
        try:
            html = requests.get(url, headers=headers, timeout=12).text
            # Discover all internal navigation pages & sections
            links = re.findall(r'href=["\']([^"\']+)["\']', html, flags=re.I)
            for lk in links:
                if "vlsiphysicaldesignocean.com" in lk or lk.startswith("/"):
                    clean_path = re.sub(r"^https?://(www\.)?vlsiphysicaldesignocean\.com", "", lk).strip("/")
                    if clean_path and not any(x in clean_path.lower() for x in (".xml", ".css", ".js", ".png", ".jpg", "wp-content", "wp-json")):
                        label = clean_path.replace("-", " ").replace("/", " > ").title()
                        found_pages.append({"path": f"/{clean_path}", "label": label})

            # Extract topic headings from homepage
            headings = re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", html, flags=re.I | re.S)
            for h in headings:
                txt = re.sub(r"<[^>]+>", "", h).strip()
                if 8 <= len(txt) <= 90:
                    found_topics.append(txt)
        except Exception:
            continue

    seen_p, unique_pages = set(), []
    for p in found_pages:
        if p["path"].lower() not in seen_p:
            seen_p.add(p["path"].lower())
            unique_pages.append(p)

    seen_t, unique_topics = set(), []
    for t in found_topics:
        if t.lower() not in seen_t:
            seen_t.add(t.lower())
            unique_topics.append(t)

    json.dump({"updated_at": datetime.now(timezone.utc).isoformat(), "pages": unique_pages[:40]}, open(PAGES_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return unique_topics[:80], unique_pages[:40]

def get_models(client):
    pref = ["models/gemini-3.5-flash-lite", "models/gemini-3.5-flash", "models/gemini-3.0-flash"]
    disc = [m.name for m in client.models.list() if "gemini" in m.name and "flash" in m.name and "2.5" not in m.name and "image" not in m.name and "audio" not in m.name]
    return list(dict.fromkeys(pref + disc))

def ensure_500_topic_queue():
    if os.path.exists(QUEUE_FILE):
        data = json.load(open(QUEUE_FILE, encoding="utf-8"))
        pending = [t for t in data.get("topics", []) if not t.get("done")]
        if pending:
            return data

    archived_titles = []
    if os.path.exists(QUEUE_FILE):
        old_data = json.load(open(QUEUE_FILE, encoding="utf-8"))
        with open(ARCHIVE_FILE, "a", encoding="utf-8") as af:
            for t in old_data.get("topics", []):
                af.write(json.dumps(t, ensure_ascii=False) + "\n")
    if os.path.exists(ARCHIVE_FILE):
        for line in open(ARCHIVE_FILE, encoding="utf-8"):
            if line.strip():
                archived_titles.append(json.loads(line).get("topic", ""))

    print("Crawling vlsiphysicaldesignocean.com pages & building 500-topic plan...", flush=True)
    site_topics, site_pages = crawl_website_structure()
    client = genai.Client(api_key=GEMINI_API_KEY)
    models = get_models(client)

    all_500 = []
    seen_lower = {x.lower() for x in archived_titles}

    for idx_d, (badge, domain_desc) in enumerate(DOMAINS):
        site_hint = f"Website reference topics: {', '.join(site_topics[idx_d*8:(idx_d+1)*8])}" if site_topics else ""
        avoid_hint = f"Never repeat: {', '.join(archived_titles[-60:])}" if archived_titles else ""
        prompt = f"""Generate exactly 50 distinct, non-overlapping ASIC Physical Design micro-video topics for '{badge}' ({domain_desc}).
{site_hint}
{avoid_hint}
Return ONLY valid JSON: list of 50 strings."""
        for m_name in models:
            try:
                raw = client.models.generate_content(model=m_name, contents=prompt).text
                items = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
                for item in items:
                    clean_t = str(item).strip()
                    if clean_t and clean_t.lower() not in seen_lower:
                        seen_lower.add(clean_t.lower())
                        all_500.append({"id": len(all_500) + 1, "badge": badge, "topic": clean_t, "done": False})
                print(f"Batch {idx_d+1}/10 ({badge}): {len(all_500)} unique topics queued", flush=True)
                break
            except Exception:
                continue

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_topics": len(all_500),
        "website_pages_found": len(site_pages),
        "topics": all_500[:500]
    }
    json.dump(payload, open(QUEUE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return payload

if __name__ == "__main__":
    ensure_500_topic_queue()
