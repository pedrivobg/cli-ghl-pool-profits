"""Phone frames + narration -> vertical mp4 (1080x1920, phone inside branded frame, captions below)."""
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
        if len(cur) >= 3 and (len(txt) > 30 or w["w"].endswith((".", ",", "?", "!"))):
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
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter,50,&H00FFFFFF,&H00FFFFFF,&H00401010,&H80000000,-1,0,0,0,100,100,0,0,1,0,2,2,60,60,78,1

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
    vf = f"[0:v]fps=30,scale=674:1460:flags=lanczos[s];color=c=#141056:s=1080x1920:r=30[bg];[bg][s]overlay=203:220:shortest=1[a];[a][2:v]overlay=0:0,format=yuv420p"
    if m["id"] in TM:
        captions(m["id"], f"seg/{m['id']}.ass")
        vf += f",subtitles=seg/{m['id']}.ass"
    vf += f",fade=t=in:st=0:d=0.35,fade=t=out:st={dur - 0.35:.2f}:d=0.35[v]"
    out = f"seg/{m['id']}.mp4"
    top = ["-loop", "1", "-i", f"top_{m['id']}.png"]
    if m["id"] in TM:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"seg/{m['id']}.txt",
             "-i", f"{m['id']}.mp3"] + top + ["-filter_complex", vf, "-t", f"{dur:.3f}",
             "-af", f"aresample=48000,adelay={int(LEAD*1000)}:all=1,apad,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS", "-map", "[v]", "-map", "1:a",
             "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", out])
    else:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"seg/{m['id']}.txt",
             "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"] + top + ["-filter_complex", vf, "-t", f"{dur:.3f}", "-map", "[v]", "-map", "1:a",
             "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", out])
    parts.append(out)
    print("seg", m["id"], round(dur, 1), len(sel), "frames")

open("seg/all.txt", "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "seg/all.txt", "-c", "copy",
     "-movflags", "+faststart", "crm-mobile.mp4"])
print(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", "crm-mobile.mp4"]).decode())
