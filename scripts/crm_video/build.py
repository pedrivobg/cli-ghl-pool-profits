"""Frames + narration -> final mp4 (1920x1080, 30 fps, burned captions, fades)."""
import json, os, subprocess, sys

D = sys.argv[1]
os.chdir(D)
FJ = json.load(open("frames.json"))
TM = {c["id"]: c for c in json.load(open("timing.json"))}
frames, marks = FJ["frames"], FJ["marks"]
LEAD = 0.5
os.makedirs("seg", exist_ok=True)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(" ".join(cmd)[:300]); print(r.stderr[-1500:]); sys.exit(1)


def ass_time(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


NAR = {c["id"]: [w for w in __import__("re").sub(r"\{\w+\}", "", c["text"]).split()] for c in json.load(open("narration.json"))["chapters"]}


def captions(cid, path):
    import re
    words = [dict(w) for w in TM[cid]["words"]]
    nar, j = NAR[cid], 0
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    for w in words:
        k = j
        while k < len(nar) and k < j + 4 and not norm(nar[k]).startswith(norm(w["w"])[:3] or "#"):
            k += 1
        if k < len(nar) and k < j + 4:
            w["w"] = nar[k]; j = k + 1
    lines, cur = [], []
    for w in words:
        cur.append(w)
        txt = " ".join(x["w"] for x in cur)
        if len(cur) >= 3 and (len(txt) > 44 or w["w"].endswith((".", ",", "?", "!"))):
            lines.append(cur); cur = []
    if cur: lines.append(cur)
    ev = []
    for i, ln in enumerate(lines):
        a = ln[0]["t"] + LEAD
        b = (lines[i + 1][0]["t"] + LEAD) if i + 1 < len(lines) else ln[-1]["t"] + ln[-1]["d"] + LEAD + 0.4
        b = min(b, ln[-1]["t"] + ln[-1]["d"] + LEAD + 1.2)
        ev.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,,0,0,0,,{' '.join(x['w'] for x in ln)}")
    hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H9E1F0B0B,0,0,0,0,100,100,0,0,3,14,0,2,200,200,46,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    open(path, "w").write(hdr + "\n".join(ev) + "\n")


parts = []
for k, m in enumerate(marks):
    t0, dur = m["t0"], m["dur"]
    t1 = t0 + dur
    idx = [i for i, f in enumerate(frames) if f["t"] <= t0]
    first = idx[-1] if idx else 0
    sel = [frames[first]] + [f for f in frames if t0 < f["t"] < t1]
    lst = []
    for i, f in enumerate(sel):
        st = max(f["t"], t0)
        en = sel[i + 1]["t"] if i + 1 < len(sel) else t1
        lst.append(f"file '{os.path.abspath(f['f'])}'\nduration {max(en - st, 0.001):.4f}")
    lst.append(f"file '{os.path.abspath(sel[-1]['f'])}'")
    open(f"seg/{m['id']}.txt", "w").write("ffconcat version 1.0\n" + "\n".join(lst) + "\n")
    vf = "fps=30,scale=1920:1080:flags=lanczos,format=yuv420p"
    vf += f",fade=t=in:st=0:d=0.35,fade=t=out:st={dur - 0.35:.2f}:d=0.35"
    if m["id"] in TM:
        captions(m["id"], f"seg/{m['id']}.ass")
        vf += f",subtitles=seg/{m['id']}.ass"
    out = f"seg/{m['id']}.mp4"
    if m["id"] in TM:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"seg/{m['id']}.txt",
             "-i", f"{m['id']}.mp3", "-vf", vf, "-t", f"{dur:.3f}",
             "-af", f"aresample=48000,adelay={int(LEAD*1000)}:all=1,apad,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS", "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "160k", out])
    else:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"seg/{m['id']}.txt",
             "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf, "-t", f"{dur:.3f}", "-map", "0:v", "-map", "1:a",
             "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "160k", out])
    parts.append(out)
    print("seg", m["id"], round(dur, 1), len(sel), "frames")

open("seg/all.txt", "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "seg/all.txt", "-c", "copy",
     "-movflags", "+faststart", "crm-walkthrough.mp4"])
print(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", "crm-walkthrough.mp4"]).decode())
