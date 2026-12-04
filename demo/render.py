"""video.html → mp4. 프레임마다 seek(t) 후 스크린샷을 ffmpeg 로 흘려 넣고, 내레이션 wav 를 장면 시각에 맞춰 섞는다.

사용:
  uv run --group media python demo/render.py --preview 5 30 90      # 특정 시점 PNG (demo/qa/)
  uv run --group media python demo/render.py                         # dist/VERIFY-exe_demo.mp4
"""
from __future__ import annotations

import argparse
import array
import json
import shutil
import subprocess
import time
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FPS = 30


def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import glob
    hits = glob.glob(str(Path.home() / "AppData/Local/Microsoft/WinGet/Packages/*FFmpeg*/**/bin/ffmpeg.exe"), recursive=True)
    if not hits:
        raise SystemExit("ffmpeg 를 찾을 수 없습니다 (winget install Gyan.FFmpeg)")
    return hits[0]


def open_page(p):
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    page.goto((HERE / "video.html").as_uri())
    page.wait_for_function("typeof window.seek === 'function'")
    return browser, page


def build_audio(scene_times: list[dict], total: float, out: Path) -> None:
    timing_src = (HERE / "timing.js").read_text(encoding="utf-8")
    timing = json.loads(timing_src[timing_src.index("{"): timing_src.rindex("}") + 1])
    first = next((HERE / "audio").glob("*.wav"))
    with wave.open(str(first)) as w:
        rate, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
    assert width == 2, "16-bit PCM 가정"
    buf = array.array("h", bytes(int(total * rate) * ch * 2))
    for st in scene_times:
        sc = timing.get(st["id"], {})
        # 새 형식: 장면 하나 = wav 하나(문단 합성). 옛 형식: 문장마다 wav.
        clips = [(sc["wav"], sc["at"])] if "wav" in sc else [(sub["wav"], sub["a"]) for sub in sc.get("subs", [])]
        for name, at in clips:
            with wave.open(str(HERE / "audio" / name)) as w:
                assert w.getframerate() == rate, f"{name}: 샘플레이트 불일치"
                data = array.array("h", w.readframes(w.getnframes()))
            off = int((st["start"] + at) * rate) * ch
            n = min(len(data), len(buf) - off)
            buf[off:off + n] = data[:n]
    with wave.open(str(out), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(buf.tobytes())


def music_loop(total: float) -> Path | None:
    """demo/music/*.mp3 짧은 클립을 끝-처음 크로스페이드로 이어 붙여 영상 길이만큼의 배경음을 만든다."""
    clips = sorted((HERE / "music").glob("*.mp3"))
    if not clips:
        return None
    ff = ffmpeg_bin()
    probe = subprocess.run([ff, "-i", str(clips[0])], capture_output=True, text=True, errors="ignore").stderr
    import re
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe).groups()
    clip_len = int(h) * 3600 + int(m) * 60 + float(s)
    xf = 3.0
    n = max(2, int(total // (clip_len - xf)) + 2)
    inputs = sum((["-i", str(clips[i % len(clips)])] for i in range(n)), [])
    chain, prev = [], "[0:a]"
    for i in range(1, n):
        out = f"[x{i}]"
        chain.append(f"{prev}[{i}:a]acrossfade=d={xf}:c1=qsin:c2=qsin{out}")
        prev = out
    dst = HERE / "_music.wav"
    subprocess.run([ff, "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain),
                    "-map", prev, "-t", f"{total:.2f}", "-ar", "44100", "-ac", "2", str(dst)], check=True)
    return dst


def mux(video: Path, narration: Path, total: float, out: Path) -> None:
    """내레이션 + (있으면) 배경음 — 말할 때 배경음이 내려가게(sidechain) 섞고 -16 LUFS 로 맞춘다."""
    ff = ffmpeg_bin()
    music = music_loop(total)
    if music is None:
        fc = "[1:a]loudnorm=I=-16:TP=-1.5:LRA=11[a]"
        inputs = ["-i", str(video), "-i", str(narration)]
    else:
        fade_out = max(0.0, total - 4)
        fc = ("[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo,asplit=2[v1][v2];"
              f"[2:a]volume=0.07,afade=t=in:d=2,afade=t=out:st={fade_out:.2f}:d=4[m];"
              "[m][v1]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=500[md];"
              "[md][v2]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]")
        inputs = ["-i", str(video), "-i", str(narration), "-i", str(music)]
    subprocess.run([ff, "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", str(out)], check=True)
    if music:
        music.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", nargs="*", type=float)
    ap.add_argument("--out", type=Path, default=ROOT / "dist" / "VERIFY-exe_demo.mp4")
    a = ap.parse_args()

    with sync_playwright() as p:
        browser, page = open_page(p)
        total = page.evaluate("window.DURATION")
        scene_times = page.evaluate("window.SCENE_TIMES")
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        if a.preview == []:  # --preview 만 주면: 모든 장면의 시작·중간·끝 직전을 점검 (오류만 보고)
            for s in scene_times:
                for t in (s["start"], s["start"] + s["dur"] / 2, s["start"] + s["dur"] - 0.05):
                    page.evaluate(f"window.seek({t})")
            print("scene sweep errors:", errors or "none")
            browser.close()
            return
        if a.preview is not None:
            qa = HERE / "qa"
            qa.mkdir(exist_ok=True)
            print("duration", round(total, 1), [(s["id"], round(s["start"], 1)) for s in scene_times])
            for t in a.preview:
                page.evaluate(f"window.seek({t})")
                page.screenshot(path=str(qa / f"t{t:06.1f}.png"))
            browser.close()
            return

        a.out.parent.mkdir(parents=True, exist_ok=True)
        tmp_video = HERE / "_video.mp4"
        tmp_audio = HERE / "_narration.wav"
        ff = ffmpeg_bin()
        proc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                                 "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                                 "-pix_fmt", "yuv420p", "-r", str(FPS), str(tmp_video)], stdin=subprocess.PIPE)
        n = int(total * FPS)
        t0 = time.time()
        for i in range(n):
            page.evaluate(f"window.seek({i / FPS})")
            proc.stdin.write(page.screenshot(type="jpeg", quality=93))
            if i % (FPS * 15) == 0:
                el = time.time() - t0
                print(f"frame {i}/{n} ({i / FPS:.0f}s) · {el:.0f}s elapsed", flush=True)
        proc.stdin.close()
        proc.wait()
        browser.close()

    build_audio(scene_times, total, tmp_audio)
    mux(tmp_video, tmp_audio, total, a.out)
    tmp_video.unlink(missing_ok=True)
    tmp_audio.unlink(missing_ok=True)
    print(f"done → {a.out} ({total:.1f}s)")


if __name__ == "__main__":
    main()
