#!/usr/bin/env python3
"""
assemble.py: build a vertical MP4 from a JSON timeline with ffmpeg.

Part of the free MakeViral skills (MIT). Python 3.8+ standard library and ffmpeg only.

    python3 assemble.py --check                      # is ffmpeg ready, which caption engine
    python3 assemble.py timeline.json -o video.mp4   # build the video

The timeline (paths are relative to the JSON file, or https links):

{
  "width": 1080, "height": 1920, "fps": 30,
  "voice": "voice.mp3",             # one narration file (optional)
  "words": [{"word": "In", "start": 0.0, "end": 0.18}, ...],   # word times of that file (optional)
  "voiceSpeed": 1.0,                # > 1 plays the voice faster and higher
  "voiceVolume": 1.0,
  "music": "music.mp3", "musicVolume": 0.15,                     # optional, loops and fades out
  "captions": {"style": "highlight", "replace": {"gonna": "going to"}},  # single | highlight | sentence | off
  "tail": 0.4,                      # seconds after the last word
  "scenes": [
    {"image": "s1.png", "line": "What the narrator says here.", "move": "zoom-in"},
    {"clip": "s2.mp4", "line": "...", "start": 0.5},
    {"card": "1,000 KM", "line": "...", "color": "#101828"},
    {"clip": "finished.mp4", "keepAudio": true},
    {"image": "logo.png", "text": "FOLLOW FOR PART 2", "duration": 2.5, "captions": [{"start": 0.2, "end": 2.3, "text": "See you tomorrow."}]}
  ]
}

Scene timing: with a voice, each scene lasts as long as its `line` is spoken (from `words`, or spread by
word count when there are no word times). A scene may also have its own `voice` file (and `words`) in
place of the top-level one. Without any voice, `duration` is used (a keepAudio clip defaults to its length).
Moves for images: zoom-in, zoom-out, pan-left, pan-right, rise, none.

Captions are burned in with ffmpeg's subtitles filter (libass) when ffmpeg has it, else drawn with Pillow
when it is installed, else left out (an .srt file is always written next to the video).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

SR = 48000
MOVES = ("zoom-in", "zoom-out", "pan-left", "pan-right", "rise", "none")
STYLES = {
    # words per caption, size, upper case, highlight the spoken word
    "single": {"group": 1, "size": 118, "upper": True, "highlight": False, "outline": 9},
    "highlight": {"group": 3, "size": 92, "upper": True, "highlight": True, "outline": 8},
    "sentence": {"group": 6, "size": 70, "upper": False, "highlight": False, "outline": 6},
}
HIGHLIGHT = (255, 222, 0)
FONT_FILES = [
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


class Fail(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# ffmpeg helpers
# ---------------------------------------------------------------------------------------------

def run(ffmpeg, args, what):
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"] + args
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise Fail(f"ffmpeg failed ({what}):\n{p.stderr.strip()[-1500:]}")


def media_duration(ffmpeg, path):
    p = subprocess.run([ffmpeg, "-hide_banner", "-i", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    if not m:
        raise Fail(f"Cannot read the length of {path}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def has_audio(ffmpeg, path):
    p = subprocess.run([ffmpeg, "-hide_banner", "-i", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return "Audio:" in p.stderr


def ffmpeg_filters(ffmpeg):
    try:
        p = subprocess.run([ffmpeg, "-hide_banner", "-filters"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        return None
    return set(re.findall(r"^\s*[A-Z.|]{2,3}\s+(\w+)\s", p.stdout, re.M))


def pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: F401
        return True
    except Exception:
        return False


def pick_engine(ffmpeg, wanted):
    filters = ffmpeg_filters(ffmpeg)
    if filters is None:
        raise Fail(f"ffmpeg not found ({ffmpeg}). Install it: macOS `brew install ffmpeg`, Ubuntu `sudo apt install ffmpeg`, Windows `winget install ffmpeg`.")
    if wanted == "none":
        return "none"
    if wanted in ("auto", "ass") and "subtitles" in filters:
        return "ass"
    if wanted == "ass":
        raise Fail("This ffmpeg has no subtitles filter (libass). Use --captions-engine pillow, or an ffmpeg with libass (macOS: brew install ffmpeg-full).")
    if pillow():
        return "pillow"
    if wanted == "pillow":
        raise Fail("Pillow is not installed: python3 -m pip install Pillow")
    return "none"


# ---------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------

def fetch(src, base, cache):
    """A local path (relative to the timeline) or an https link (downloaded once into the work folder)."""
    if not src:
        return None
    if re.match(r"^https?://", src):
        ext = os.path.splitext(src.split("?")[0])[1][:6] or ".bin"
        dest = os.path.join(cache, hashlib.sha1(src.encode()).hexdigest()[:16] + ext)
        if not os.path.exists(dest):
            req = urllib.request.Request(src, headers={"User-Agent": "makeviral-skills-assembler"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                    shutil.copyfileobj(r, f)
            except Exception as e:  # an expired or wrong link
                raise Fail(f"Cannot download {src}: {e}. Get a fresh link (get_creation) or download the file and use its path.")
            os.replace(dest + ".part", dest)
        return dest
    path = src if os.path.isabs(src) else os.path.join(base, src)
    if not os.path.exists(path):
        raise Fail(f"File not found: {src}")
    return path


def tokens(text):
    return [t for t in re.split(r"\s+", (text or "").strip()) if t]


def spread_words(text, start, end):
    """Word times spread over [start, end] by word length, for a line with no word times."""
    words = tokens(text)
    if not words or end <= start:
        return []
    weights = [len(w) + 2 for w in words]
    total = float(sum(weights))
    out, t = [], start
    for w, k in zip(words, weights):
        d = (end - start) * k / total
        out.append({"word": w, "start": t, "end": t + d})
        t += d
    return out


def clean_words(words, speed):
    out = []
    for w in words or []:
        text = str(w.get("word", w.get("text", ""))).strip()
        if not text:
            continue
        out.append({"word": text, "start": float(w["start"]) / speed, "end": float(w["end"]) / speed})
    return out


def prepare_voice(ffmpeg, src, speed, dest):
    """Any audio -> 48 kHz stereo WAV; speed > 1 plays it faster with the pitch going up (like a sped-up clip)."""
    af = f"aresample={SR}"
    if abs(speed - 1.0) > 1e-3:
        af = f"aresample={SR},asetrate={int(SR * speed)},aresample={SR}"
    run(ffmpeg, ["-i", src, "-vn", "-af", af, "-ac", "2", "-ar", str(SR), dest], "voice")
    return media_duration(ffmpeg, dest)


# ---------------------------------------------------------------------------------------------
# Timing
# ---------------------------------------------------------------------------------------------

def plan(tl, base, work, ffmpeg):
    """Scene start and end times, the word list of the captions, and the voice track."""
    scenes = tl.get("scenes") or []
    if not scenes:
        raise Fail("The timeline has no scenes.")
    speed = float(tl.get("voiceSpeed", 1.0))
    tail = float(tl.get("tail", 0.4))
    cache = os.path.join(work, "media")
    os.makedirs(cache, exist_ok=True)
    words, voice_parts = [], []

    if tl.get("voice"):
        vfile = os.path.join(work, "voice.wav")
        vdur = prepare_voice(ffmpeg, fetch(tl["voice"], base, cache), speed, vfile)
        words = clean_words(tl.get("words"), speed)
        lines = [s.get("line", "") for s in scenes]
        if not words:
            words = spread_words(" ".join(lines), 0.0, vdur)
        counts = [len(tokens(l)) for l in lines]
        if sum(counts) == 0:
            counts = [1] * len(scenes)
        if sum(counts) != len(words):  # the voice said a different number of words: scale the counts
            scale = len(words) / float(sum(counts))
            acc, fixed = 0.0, []
            for c in counts:
                acc += c * scale
                fixed.append(int(round(acc)) - sum(fixed))
            counts = fixed
        bounds, i = [], 0
        for c in counts:
            bounds.append(words[i]["start"] if c > 0 and i < len(words) else None)
            i += c
        starts = []
        for k, b in enumerate(bounds):
            starts.append(0.0 if k == 0 else (b if b is not None else starts[-1]))
        end_all = max(vdur, words[-1]["end"] if words else 0) + tail
        times = [(starts[k], starts[k + 1] if k + 1 < len(starts) else end_all) for k in range(len(scenes))]
        voice_parts = [(vfile, 0.0)]
    else:
        t, times = 0.0, []
        for k, s in enumerate(scenes):
            if s.get("voice"):
                vfile = os.path.join(work, f"voice{k:03d}.wav")
                vdur = prepare_voice(ffmpeg, fetch(s["voice"], base, cache), speed, vfile)
                w = clean_words(s.get("words"), speed) or spread_words(s.get("line", ""), 0.0, vdur)
                words += [{**x, "start": x["start"] + t, "end": x["end"] + t} for x in w]
                voice_parts.append((vfile, t))
                d = max(vdur + float(s.get("pause", 0.15)), float(s.get("duration", 0)))
            elif s.get("duration"):
                d = float(s["duration"])
                words += spread_words(s.get("line", ""), t, t + d)
            elif s.get("clip") and s.get("keepAudio"):
                d = media_duration(ffmpeg, fetch(s["clip"], base, cache)) - float(s.get("start", 0))
            else:
                d = 3.0
                words += spread_words(s.get("line", ""), t, t + d)
            times.append((t, t + d))
            t += d
        if times and voice_parts and tail:
            times[-1] = (times[-1][0], times[-1][1] + tail)
    times = [(a, max(b, a + 0.5)) for a, b in times]
    # make the scenes touch: each one starts where the one before ends
    fixed, t = [], 0.0
    for a, b in times:
        fixed.append((t, t + (b - a)))
        t += b - a
    return fixed, words, voice_parts


# ---------------------------------------------------------------------------------------------
# Scenes -> segments
# ---------------------------------------------------------------------------------------------

def hex_color(c, default="0x101828"):
    c = (c or "").strip().lstrip("#")
    return "0x" + c if re.fullmatch(r"[0-9a-fA-F]{6}", c) else default


def zoom_expr(move, n):
    n = max(n, 1)
    p = f"(on/{n})"
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if move == "zoom-out":
        return f"1.15-0.15*{p}", cx, cy
    if move == "pan-left":
        return "1.12", f"(iw-iw/zoom)*(1-{p})", cy
    if move == "pan-right":
        return "1.12", f"(iw-iw/zoom)*{p}", cy
    if move == "rise":
        return "1.12", cx, f"(ih-ih/zoom)*(1-{p})"
    if move == "none":
        return "1", cx, cy
    return f"1+0.15*{p}", cx, cy


def make_segment(ffmpeg, s, dur, k, tl, base, work):
    W, H, fps = int(tl.get("width", 1080)), int(tl.get("height", 1920)), int(tl.get("fps", 30))
    cache = os.path.join(work, "media")
    out = os.path.join(work, f"seg{k:03d}.mp4")
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(fps),
           "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-t", f"{dur:.3f}", out]
    silence = ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", f"anullsrc=r={SR}:cl=stereo"]
    cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if s.get("clip"):
        src = fetch(s["clip"], base, cache)
        vf = f"{cover},fps={fps},tpad=stop_mode=clone:stop_duration={dur:.3f},trim=duration={dur:.3f},setpts=PTS-STARTPTS"
        args = ["-ss", str(float(s.get("start", 0))), "-i", src]
        if s.get("keepAudio") and has_audio(ffmpeg, src):
            af = f"aresample={SR},apad,atrim=0:{dur:.3f},volume={float(s.get('volume', 1.0))}"
            run(ffmpeg, args + ["-filter_complex", f"[0:v]{vf}[v];[0:a]{af}[a]", "-map", "[v]", "-map", "[a]"] + enc, f"clip {k + 1}")
        else:
            run(ffmpeg, args + silence + ["-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a"] + enc, f"clip {k + 1}")
    elif s.get("image"):
        src = fetch(s["image"], base, cache)
        n = int(round(dur * fps))
        z, x, y = zoom_expr(s.get("move", "zoom-in"), n)
        vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},setsar=1,"
              f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={fps}")
        run(ffmpeg, ["-i", src] + silence + ["-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a"] + enc, f"image {k + 1}")
    else:  # a card, or a plain color scene
        color = hex_color(s.get("color"))
        run(ffmpeg, ["-f", "lavfi", "-i", f"color=c={color}:s={W}x{H}:r={fps}:d={dur:.3f}"] + silence + ["-map", "0:v", "-map", "1:a"] + enc, f"card {k + 1}")
    return out


# ---------------------------------------------------------------------------------------------
# Captions
# ---------------------------------------------------------------------------------------------

def caption_events(tl, scenes, times, words):
    """[(start, end, kind, payload)]: kind 'cap' = [(word, highlighted)], 'card' = text."""
    cfg = tl.get("captions") or {}
    style = STYLES.get(cfg.get("style", "highlight"))
    replace = {k.lower(): v for k, v in (cfg.get("replace") or {}).items()}
    events = []

    def show(w):
        core = re.sub(r"^\W+|\W+$", "", w)
        rep = replace.get(core.lower())
        if rep:
            w = w.replace(core, rep[0].upper() + rep[1:] if core[:1].isupper() else rep)
        return w.upper() if style and style["upper"] else w

    scene_caps = any(s.get("captions") for s in scenes)
    if style and words and not scene_caps:
        g = style["group"]
        for i in range(0, len(words), g):
            grp = words[i:i + g]
            nxt = words[i + g]["start"] if i + g < len(words) else grp[-1]["end"] + 0.3
            end_grp = min(max(grp[-1]["end"], grp[-1]["start"] + 0.25), nxt) if nxt > grp[-1]["start"] else grp[-1]["end"]
            if style["highlight"] and len(grp) > 1:
                for j, w in enumerate(grp):
                    a = w["start"] if j else min(w["start"], grp[0]["start"])
                    b = grp[j + 1]["start"] if j + 1 < len(grp) else end_grp
                    events.append((a, b, "cap", [(show(x["word"]), x is w) for x in grp]))
            else:
                events.append((grp[0]["start"], end_grp, "cap", [(show(x["word"]), False) for x in grp]))
    for s, (a, b) in zip(scenes, times):
        for c in s.get("captions") or []:
            if style:
                events.append((a + float(c["start"]), min(b, a + float(c["end"])), "cap", [(show(t), False) for t in tokens(c["text"])]))
        text = s.get("card") or s.get("text")
        if text:
            events.append((a, b, "card", str(text)))
    return [e for e in events if e[1] - e[0] > 0.02]


def ts_ass(t):
    cs = int(round(max(t, 0) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ts_srt(t):
    ms = int(round(max(t, 0) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(events, path):
    caps = [e for e in events if e[2] == "cap" and not any(h for _, h in e[3][1:])]
    lines, n = [], 0
    seen = set()
    for a, b, _, words in sorted(caps, key=lambda e: e[0]):
        key = (round(a, 2), " ".join(w for w, _ in words))
        if key in seen:
            continue
        seen.add(key)
        n += 1
        lines += [str(n), f"{ts_srt(a)} --> {ts_srt(b)}", " ".join(w for w, _ in words), ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_ass(tl, events, path):
    W, H = int(tl.get("width", 1080)), int(tl.get("height", 1920))
    cfg = tl.get("captions") or {}
    st = STYLES.get(cfg.get("style", "highlight")) or STYLES["highlight"]
    font = cfg.get("fontName", "Arial Black")
    margin = int(H * float(cfg.get("position", 0.30)))

    def esc(t):
        return t.replace("\\", "\\\\").replace("{", "(").replace("}", ")")

    head = (
        "[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n"
        f"PlayResX: {W}\nPlayResY: {H}\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
        "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Cap,{font},{st['size']},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{st['outline']},2,2,70,70,{margin},1\n"
        f"Style: Card,{font},{int(st['size'] * 1.25)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,10,3,5,80,80,0,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    yellow = "{\\c&H00DEFF&}"
    rows = []
    for a, b, kind, payload in sorted(events, key=lambda e: e[0]):
        if kind == "card":
            rows.append(f"Dialogue: 1,{ts_ass(a)},{ts_ass(b)},Card,,0,0,0,,{esc(payload)}")
        else:
            text = " ".join((yellow + esc(w) + "{\\c&HFFFFFF&}") if hi else esc(w) for w, hi in payload)
            rows.append(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},Cap,,0,0,0,,{text}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(rows) + "\n")


def pillow_track(tl, events, total, work, ffmpeg):
    """Captions drawn with Pillow into one transparent video (PNG frames in a MOV), to overlay once."""
    from PIL import Image, ImageDraw, ImageFont

    W, H = int(tl.get("width", 1080)), int(tl.get("height", 1920))
    cfg = tl.get("captions") or {}
    st = STYLES.get(cfg.get("style", "highlight")) or STYLES["highlight"]
    font_file = cfg.get("fontFile") or next((f for f in FONT_FILES if os.path.exists(f)), None)

    def font(size):
        if font_file:
            return ImageFont.truetype(font_file, size)
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()

    fcap, fcard = font(st["size"]), font(int(st["size"] * 1.25))
    base_y = H - int(H * float(cfg.get("position", 0.30)))

    def wrap(draw, items, f, maxw):
        rows, row = [], []
        for w, hi in items:
            test = " ".join(x for x, _ in row + [(w, hi)])
            if row and draw.textlength(test, font=f) > maxw:
                rows.append(row)
                row = []
            row.append((w, hi))
        if row:
            rows.append(row)
        return rows

    def draw_block(draw, items, f, stroke, bottom=None, center=None):
        rows = wrap(draw, items, f, W - 140)
        lh = int(f.size * 1.15) if hasattr(f, "size") else 40
        y = (bottom - lh * len(rows)) if bottom is not None else (center - lh * len(rows) // 2)
        space = draw.textlength(" ", font=f)
        for row in rows:
            width = sum(draw.textlength(w, font=f) for w, _ in row) + space * (len(row) - 1)
            x = (W - width) / 2
            for w, hi in row:
                draw.text((x, y), w, font=f, fill=HIGHLIGHT if hi else (255, 255, 255), stroke_width=stroke, stroke_fill=(0, 0, 0))
                x += draw.textlength(w, font=f) + space
            y += lh

    cuts = sorted({0.0, total} | {max(0.0, min(total, t)) for e in events for t in (e[0], e[1])})
    frames_dir = os.path.join(work, "captions")
    os.makedirs(frames_dir, exist_ok=True)
    listing, cache = [], {}
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 0.001:
            continue
        active = [e for e in events if e[0] <= a + 1e-6 and e[1] >= b - 1e-6]
        key = json.dumps([[e[2], e[3]] for e in active])
        if key not in cache:
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            for _, _, kind, payload in active:
                if kind == "card":
                    draw_block(d, [(w, False) for w in tokens(payload)], fcard, 10, center=H // 2)
                else:
                    draw_block(d, payload, fcap, st["outline"], bottom=base_y)
            name = os.path.join(frames_dir, f"c{len(cache):04d}.png")
            img.save(name)
            cache[key] = name
        listing.append((cache[key], b - a))
    lst = os.path.join(work, "captions.txt")
    with open(lst, "w") as f:
        for name, d in listing:
            f.write(f"file '{name}'\nduration {d:.3f}\n")
        f.write(f"file '{listing[-1][0]}'\n")
    out = os.path.join(work, "captions.mov")
    run(ffmpeg, ["-f", "concat", "-safe", "0", "-i", lst, "-vf", f"fps={int(tl.get('fps', 30))},format=rgba", "-c:v", "png", "-t", f"{total:.3f}", out], "captions")
    return out


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------

def build(tl_path, out, ffmpeg, engine_wanted, work=None, keep=False):
    with open(tl_path, encoding="utf-8") as f:
        tl = json.load(f)
    base = os.path.dirname(os.path.abspath(tl_path))
    engine = pick_engine(ffmpeg, engine_wanted) if (tl.get("captions") or {}).get("style", "highlight") != "off" else "none"
    own_work = work is None
    work = work or tempfile.mkdtemp(prefix="mv-assemble-")
    os.makedirs(work, exist_ok=True)
    try:
        scenes = tl["scenes"]
        times, words, voice_parts = plan(tl, base, work, ffmpeg)
        total = times[-1][1]
        segs = [make_segment(ffmpeg, s, b - a, k, tl, base, work) for k, (s, (a, b)) in enumerate(zip(scenes, times))]
        lst = os.path.join(work, "scenes.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in segs)
        joined = os.path.join(work, "joined.mp4")
        run(ffmpeg, ["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], "join")

        events = caption_events(tl, scenes, times, words)
        stem = os.path.splitext(out)[0]
        write_srt(events, stem + ".srt")
        inputs, vf_chain, audio = ["-i", joined], None, ["[0:a]"]
        if engine == "ass" and events:
            ass = os.path.join(work, "captions.ass")
            write_ass(tl, events, ass)
            shutil.copy(ass, stem + ".ass")
            esc = ass.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
            vf_chain = f"[0:v]subtitles=filename='{esc}'[v]"
        elif engine == "pillow" and events:
            inputs += ["-i", pillow_track(tl, events, total, work, ffmpeg)]
            vf_chain = "[0:v][1:v]overlay=0:0:format=auto[v]"
        parts = []
        n = len(inputs) // 2
        for vfile, offset in voice_parts:
            inputs += ["-i", vfile]
            ms = int(round(offset * 1000))
            parts.append(f"[{n}:a]adelay={ms}|{ms},volume={float(tl.get('voiceVolume', 1.0))}[a{n}]")
            audio.append(f"[a{n}]")
            n += 1
        if tl.get("music"):
            inputs += ["-stream_loop", "-1", "-i", fetch(tl["music"], base, os.path.join(work, "media"))]
            fade = max(total - 1.5, 0)
            parts.append(f"[{n}:a]aresample={SR},volume={float(tl.get('musicVolume', 0.15))},atrim=0:{total:.3f},afade=t=out:st={fade:.3f}:d=1.5[a{n}]")
            audio.append(f"[a{n}]")
            n += 1
        mix = f"{''.join(audio)}amix=inputs={len(audio)}:duration=first:normalize=0,alimiter=limit=0.95[aout]" if len(audio) > 1 else "[0:a]anull[aout]"
        graph = ";".join([x for x in [vf_chain] if x] + parts + [mix])
        vmap = "[v]" if vf_chain else "0:v"
        run(ffmpeg, inputs + ["-filter_complex", graph, "-map", vmap, "-map", "[aout]", "-c:v", "libx264", "-preset", "medium",
                              "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                              "-t", f"{total:.3f}", out], "final")
        print(json.dumps({"output": out, "seconds": round(total, 2), "scenes": len(scenes), "captions": engine,
                          "srt": stem + ".srt", "sceneTimes": [[round(a, 2), round(b, 2)] for a, b in times]}, indent=2))
    finally:
        if own_work and not keep:
            shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="Build a vertical MP4 from a JSON timeline (MakeViral skills).")
    ap.add_argument("timeline", nargs="?", help="timeline JSON file")
    ap.add_argument("-o", "--output", default="video.mp4")
    ap.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"), help="ffmpeg binary (or env FFMPEG)")
    ap.add_argument("--captions-engine", default="auto", choices=["auto", "ass", "pillow", "none"])
    ap.add_argument("--workdir", help="keep the work files here")
    ap.add_argument("--check", action="store_true", help="only check ffmpeg and the caption engine")
    a = ap.parse_args()
    try:
        if a.check:
            engine = pick_engine(a.ffmpeg, a.captions_engine)
            note = {"ass": "burned in with libass", "pillow": "burned in with Pillow",
                    "none": "NOT burned in (install Pillow: python3 -m pip install Pillow, or an ffmpeg with libass)"}[engine]
            print(f"ffmpeg OK. Captions: {note}.")
            return
        if not a.timeline:
            ap.error("give a timeline JSON file, or --check")
        build(a.timeline, os.path.abspath(a.output), a.ffmpeg, a.captions_engine, a.workdir, keep=bool(a.workdir))
    except Fail as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
