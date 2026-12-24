import os, re, glob, json, textwrap
from PIL import Image, ImageDraw, ImageFont
Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import (
    VideoFileClip, AudioFileClip, ImageClip,
    CompositeVideoClip, CompositeAudioClip, concatenate_videoclips
)

meta = json.load(open("video_meta.json", encoding="utf-8"))
W, H = 720, 1280
script_text = meta["script"]

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = None
if not os.path.exists(FONT_REG):
    FONT_REG = FONT_BOLD

def get_font(path, size):
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size=size)

voice_audio = AudioFileClip("voice.mp3")
target_duration = min(voice_audio.duration, 32.0)
voice_audio = voice_audio.subclip(0, target_duration)
final_audio = CompositeAudioClip([voice_audio.volumex(1.2), AudioFileClip("bgm_ready.wav").subclip(0, target_duration)])

# Fast 2.2s cuts for energetic pacing
clip_files = sorted(glob.glob("clip_*.mp4"), key=lambda x: int(re.search(r'(\d+)', x).group(1)))
clips = []
for vf in clip_files:
    try:
        rc = VideoFileClip(vf).without_audio()
        rc = rc.subclip(0, min(rc.duration, 2.2))
        rc = rc.resize(height=H).crop(x_center=rc.w / 2, width=W, height=H)
        clips.append(rc)
    except Exception:
        continue

if clips:
    base_video = concatenate_videoclips(clips, method="compose")
    if base_video.duration < target_duration:
        base_video = base_video.loop(duration=target_duration)
    else:
        base_video = base_video.subclip(0, target_duration)
else:
    Image.new("RGB", (W, H), (10, 22, 46)).save("fallback_bg.jpg")
    base_video = ImageClip("fallback_bg.jpg").set_duration(target_duration)

# Top festive banner inside Reel safe margin (y=110)
top_banner = Image.new("RGBA", (W - 80, 76), (12, 55, 88, 240))
bd = ImageDraw.Draw(top_banner)
bd.rectangle([0, 0, W - 81, 75], outline=(255, 215, 70, 255), width=3)
bd.text(((W - 80) // 2, 38), meta.get("top_badge", "35% OFF • 24 DEC – 3 JAN").upper(),
        fill=(255, 230, 80, 255), font=get_font(FONT_BOLD, 30), anchor="mm")
top_banner.save("top_banner.png")

# Bottom URL watermark inside Reel safe margin (y=1050)
wm_banner = Image.new("RGBA", (W - 80, 52), (5, 15, 30, 215))
wd = ImageDraw.Draw(wm_banner)
wd.text(((W - 80) // 2, 26), "https://vlsiphysicaldesignocean.com",
        fill=(110, 240, 255, 255), font=get_font(FONT_BOLD, 24), anchor="mm")
wm_banner.save("wm_banner.png")

def fmt_srt(sec):
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

sub_clips = [
    base_video,
    ImageClip("top_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 110)),
    ImageClip("wm_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 1050))
]

timed_caps = meta.get("timed_captions", [])
end_card_data = meta.get("end_card")
end_card_start = 23.0 if target_duration > 24.0 else max(target_duration - 6.5, 0.0)

with open("captions.srt", "w", encoding="utf-8") as srt_out:
    for idx, item in enumerate(timed_caps, 1):
        s_t = float(item["start"])
        e_t = min(float(item["end"]), target_duration)
        if s_t >= target_duration:
            break
        srt_out.write(f"{idx}\n{fmt_srt(s_t)} --> {fmt_srt(e_t)}\n{item['text'].replace(chr(10), ' ')}\n\n")

        # Skip overlay after 23s when full end-card takes over
        if end_card_data and s_t >= end_card_start:
            continue

        dur = min(e_t, end_card_start) - s_t if end_card_data else (e_t - s_t)
        if dur <= 0.1:
            continue

        card_w, card_h = W - 80, 320
        cap_img = Image.new("RGBA", (card_w, card_h), (8, 18, 38, 225))
        d = ImageDraw.Draw(cap_img)
        d.rectangle([0, 0, card_w - 1, card_h - 1], outline=(0, 230, 215, 255), width=3)

        if item.get("highlight") == "35% OFF":
            # Make 35% OFF the largest text on screen (118pt)
            d.text((card_w // 2, 105), "35% OFF", fill=(255, 220, 60, 255),
                   font=get_font(FONT_BOLD, 118), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0, 255))
            d.text((card_w // 2, 215), "INDIA PLANS AT", fill=(255, 255, 255, 255),
                   font=get_font(FONT_BOLD, 32), anchor="mm")
            d.text((card_w // 2, 265), "VLSI PHYSICAL DESIGN OCEAN", fill=(100, 245, 255, 255),
                   font=get_font(FONT_BOLD, 30), anchor="mm")
        else:
            lines = []
            for raw_line in item["text"].split("\n"):
                lines.extend(textwrap.wrap(raw_line, width=26))
            wrapped = "\n".join(lines[:4])
            d.multiline_text((card_w // 2, card_h // 2), wrapped, fill=(255, 255, 255, 255),
                             font=get_font(FONT_BOLD, 38), anchor="mm", align="center",
                             spacing=14, stroke_width=2, stroke_fill=(0, 0, 0, 255))

        cap_path = f"sub_{idx}.png"
        cap_img.save(cap_path)
        sub_clips.append(ImageClip(cap_path).set_start(s_t).set_duration(dur).set_position(("center", 680)))

# Build final pricing & offer end-card (23s to end) inside Reel safe zone
if end_card_data and target_duration > end_card_start:
    ec_w, ec_h = W - 72, 830
    ec_img = Image.new("RGBA", (ec_w, ec_h), (9, 19, 42, 248))
    ed = ImageDraw.Draw(ec_img)
    ed.rectangle([0, 0, ec_w - 1, ec_h - 1], outline=(255, 210, 65, 255), width=4)

    # Header & Offer Dates
    ed.text((ec_w // 2, 48), "CHRISTMAS & NEW YEAR 35% OFF", fill=(255, 220, 65, 255),
            font=get_font(FONT_BOLD, 30), anchor="mm")
    ed.text((ec_w // 2, 95), "24 Dec 2026 to 3 Jan 2027", fill=(110, 245, 255, 255),
            font=get_font(FONT_BOLD, 28), anchor="mm")
    ed.text((ec_w // 2, 132), "Ends January 3 at 11:59 PM IST", fill=(220, 235, 255, 255),
            font=get_font(FONT_REG, 22), anchor="mm")

    # Pricing rows with strikethrough original prices
    y_pos = 195
    f_dur = get_font(FONT_BOLD, 30)
    f_new = get_font(FONT_BOLD, 36)
    f_old = get_font(FONT_REG, 28)

    for plan in end_card_data["plans"]:
        ed.rounded_rectangle([28, y_pos - 30, ec_w - 28, y_pos + 32], radius=12,
                             fill=(18, 36, 72, 255), outline=(45, 95, 155, 255), width=2)
        ed.text((52, y_pos), plan["duration"], fill=(255, 255, 255, 255), font=f_dur, anchor="lm")
        ed.text((345, y_pos), plan["offer"], fill=(255, 225, 70, 255), font=f_new, anchor="lm")

        orig_txt = plan["original"]
        orig_x = 490
        ed.text((orig_x, y_pos), orig_txt, fill=(185, 195, 210, 255), font=f_old, anchor="lm")
        bbox = ed.textbbox((orig_x, y_pos), orig_txt, font=f_old, anchor="lm")
        ed.line([(bbox[0] - 4, y_pos), (bbox[2] + 4, y_pos)], fill=(255, 85, 85, 255), width=3)
        y_pos += 82

    # Eligibility & Final CTA
    ed.text((ec_w // 2, y_pos + 22), end_card_data["note"], fill=(150, 245, 200, 255),
            font=get_font(FONT_BOLD, 21), anchor="mm")
    ed.text((ec_w // 2, y_pos + 74), end_card_data["cta"], fill=(255, 225, 70, 255),
            font=get_font(FONT_BOLD, 36), anchor="mm")
    ed.text((ec_w // 2, y_pos + 125), end_card_data["url"], fill=(110, 245, 255, 255),
            font=get_font(FONT_BOLD, 24), anchor="mm")

    ec_img.save("end_card.png")
    sub_clips.append(
        ImageClip("end_card.png")
        .set_start(end_card_start)
        .set_duration(target_duration - end_card_start)
        .set_position(("center", 205))
    )

print("3. Rendering 35% OFF Promo Reel with safe margins and pricing end-card...", flush=True)
final_video = CompositeVideoClip(sub_clips).set_audio(final_audio)
final_video.write_videofile("vlsi_ocean_ready.mp4", fps=24, codec="libx264", audio_codec="aac", logger=None)
print("4. Master promo video rendered cleanly! Publishing...", flush=True)
