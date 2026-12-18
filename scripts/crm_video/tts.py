"""Narration per chapter: mp3 + word timings + cue times (cue = {name} marker before a word)."""
import asyncio, json, re, subprocess, sys
import certifi
certifi.where = lambda: "/root/.ccr/ca-bundle.crt"
import edge_tts

D = sys.argv[1]
cfg = json.load(open(f"{D}/narration.json"))


async def one(ch):
    raw = ch["text"]
    tokens = re.findall(r"\{(\w+)\}|(\S+)", raw)
    clean, cues, wi = [], {}, 0
    for cue, word in tokens:
        if cue:
            cues[cue] = wi
        else:
            clean.append(word); wi += 1
    text = " ".join(clean)
    com = edge_tts.Communicate(text, cfg["voice"], rate=cfg["rate"], boundary="WordBoundary")
    words, audio = [], bytearray()
    async for m in com.stream():
        if m["type"] == "audio":
            audio += m["data"]
        elif m["type"] == "WordBoundary":
            words.append({"t": m["offset"] / 1e7, "d": m["duration"] / 1e7, "w": m["text"]})
    open(f"{D}/{ch['id']}.mp3", "wb").write(audio)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{D}/{ch['id']}.mp3"]))
    # map cue word index (in clean words) to boundary word time; boundaries skip punctuation-only tokens
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    bi, idx_time = 0, []
    for w in clean:
        nw = norm(w)
        while bi < len(words) and norm(words[bi]["w"]) == "" :
            bi += 1
        if bi < len(words) and nw and (norm(words[bi]["w"]).startswith(nw[:3]) or nw.startswith(norm(words[bi]["w"])[:3])):
            idx_time.append(words[bi]["t"]); bi += 1
        else:
            idx_time.append(idx_time[-1] if idx_time else 0.0)
    cue_t = {k: (idx_time[v] if v < len(idx_time) else dur) for k, v in cues.items()}
    return {"id": ch["id"], "title": ch["title"], "dur": dur, "cues": cue_t, "words": words}


async def main():
    out = [await one(ch) for ch in cfg["chapters"]]
    json.dump(out, open(f"{D}/timing.json", "w"), indent=1)
    for o in out:
        print(o["id"], round(o["dur"], 1), {k: round(v, 1) for k, v in o["cues"].items()})
    print("total", round(sum(o["dur"] for o in out), 1))

asyncio.run(main())
