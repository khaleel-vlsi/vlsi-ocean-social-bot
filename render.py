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
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = None

voice_audio = AudioFileClip("voice.mp3")
target_duration = min(voice_audio.duration, 52.0)
voice_audio = voice_audio.subclip(0, target_duration)
final_audio = CompositeAudioClip([voice_audio.volumex(1.18), AudioFileClip("bgm_ready.wav")])

clip_files = sorted(glob.glob("clip_*.mp4"), key=lambda x: int(re.search(r'(\d+)', x).group(1)))
clips = []
for vf in clip_files:
    try:
        rc = VideoFileClip(vf).without_audio()
        rc = rc.subclip(0, min(rc.duration, 3.2))
        rc = rc.resize(height=H).crop(x_center=rc.w / 2, width=W, height=H)
        clips.append(rc)
    except Exception:
        continue

if clips:
    base_video = concatenate_videoclips(clips, method="compose").subclip(0, target_duration)
else:
    Image.new("RGB", (W, H), (10, 24, 48)).save("fallback_bg.jpg")
    base_video = ImageClip("fallback_bg.jpg").set_duration(target_duration)

top_banner = Image.new("RGBA", (W, 95), (6, 95, 130, 240))
bd = ImageDraw.Draw(top_banner)
font_top = ImageFont.truetype(FONT_BOLD, 36) if FONT_BOLD else ImageFont.load_default(size=36)
bd.text((W // 2, 47), meta.get("top_badge", "VLSI INTERVIEW Q&A").upper(), fill=(255, 235, 60, 255), font=font_top, anchor="mm")
top_banner.save("top_banner.png")

wm_banner = Image.new("RGBA", (W, 55), (0, 0, 0, 180))
wd = ImageDraw.Draw(wm_banner)
font_wm = ImageFont.truetype(FONT_BOLD, 26) if FONT_BOLD else ImageFont.load_default(size=26)
wd.text((W // 2, 27), "vlsiphysicaldesignocean.com", fill=(120, 235, 255, 255), font=font_wm, anchor="mm")
wm_banner.save("wm_banner.png")

def fmt_srt(sec):
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

raw_phrases = [p.strip() for p in re.split(r'(?<=[.!?,;])\s+', script_text) if p.strip()]
phrases = [" ".join(p.split()[i:i+5]) for p in raw_phrases for i in range(0, len(p.split()), 5)]
total_chars = max(sum(len(p) for p in phrases), 1)

sub_clips = [
    base_video,
    ImageClip("top_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 75)),
    ImageClip("wm_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 1065))
]
font_sub = ImageFont.truetype(FONT_BOLD, 42) if FONT_BOLD else ImageFont.load_default(size=42)
cur_s = 0.0

with open("captions.srt", "w", encoding="utf-8") as srt_out:
    for idx, phrase in enumerate(phrases, 1):
        dur = target_duration * (len(phrase) / total_chars)
        end_s = min(cur_s + dur, target_duration)
        if end_s - cur_s < 0.25:
            continue
        srt_out.write(f"{idx}\n{fmt_srt(cur_s)} --> {fmt_srt(end_s)}\n{phrase}\n\n")
        wrapped = "\n".join(textwrap.wrap(phrase.upper(), width=22)[:2])
        cap_img = Image.new("RGBA", (W, 150), (0, 0, 0, 210))
        d = ImageDraw.Draw(cap_img)
        d.multiline_text((W // 2, 75), wrapped, fill=(255, 235, 55, 255), font=font_sub, anchor="mm", align="center", stroke_width=3, stroke_fill=(0, 0, 0, 255))
        cap_path = f"sub_{idx}.png"
        cap_img.save(cap_path)
        sub_clips.append(ImageClip(cap_path).set_start(cur_s).set_duration(end_s - cur_s).set_position(("center", 880)))
        cur_s = end_s

print(f"3. Rendering master vertical video with {len(sub_clips) - 3} yellow captions...", flush=True)
final_video = CompositeVideoClip(sub_clips).set_audio(final_audio)
final_video.write_videofile("vlsi_ocean_ready.mp4", fps=24, codec="libx264", audio_codec="aac", logger=None)
print("4. Master video rendered cleanly! Publishing to YouTube, Instagram & LinkedIn...", flush=True)
