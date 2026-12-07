#!/usr/bin/env python3
"""
POV Jogja-Solo Daily Animated TikTok Video Generator
Renders a 1080x1920 30fps animated video with 100% consistent Mas POV mascot,
Indonesian neural voiceover, audio-synced lip movement, karaoke TikTok subtitles,
and copyright-free lo-fi roadtrip background music.
"""

import asyncio
import base64
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import edge_tts
import numpy as np
from playwright.sync_api import sync_playwright

FPS = 24
WIDTH = 1080
HEIGHT = 1920
SAMPLE_RATE = 44100
SCENE_GAP_SEC = 0.42
OUTRO_PAD_SEC = 0.65


async def synthesize_scene_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: str):
    """Generate TTS MP3 and extract exact word boundary timestamps (ms) with automatic retry."""
    last_err = None
    for attempt in range(1, 5):
        try:
            comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
            words = []
            with open(out_mp3, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        start_ms = chunk["offset"] / 10000.0
                        dur_ms = chunk["duration"] / 10000.0
                        words.append({
                            "text": chunk["text"],
                            "start_ms": start_ms,
                            "end_ms": start_ms + dur_ms,
                        })
            if os.path.getsize(out_mp3) > 1000:
                return words
            raise RuntimeError("Empty audio received from edge-tts")
        except Exception as e:
            last_err = e
            print(f"  [TTS retry {attempt}/4] {e}", flush=True)
            await asyncio.sleep(1.5 * attempt)
    raise last_err


def decode_mp3_to_float(mp3_path: str, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Decode MP3 to mono float32 numpy array at target sample rate."""
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", mp3_path,
        "-ac", "1", "-ar", str(sr),
        "-f", "f32le", "pipe:1"
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, check=True)
    return np.frombuffer(res.stdout, dtype=np.float32)


def generate_lofi_bgm(duration_sec: float, scene_starts: list, sr: int = SAMPLE_RATE) -> np.ndarray:
    """
    Generate a warm, pleasant, 100% copyright-free chill roadtrip lo-fi groove
    (Rhodes electric piano chords + warm bass + gentle soft beat + subtle scene whoosh).
    """
    n_samples = int(math.ceil(duration_sec * sr))
    t = np.arange(n_samples, dtype=np.float32) / sr
    bgm = np.zeros(n_samples, dtype=np.float32)

    bpm = 104.0
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0

    # Warm roadtrip progression: Fmaj7 -> G6 -> Em7 -> Am7
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [196.00, 246.94, 293.66, 329.63],  # G6
        [164.81, 196.00, 246.94, 293.66],  # Em7
        [220.00, 261.63, 329.63, 392.00],  # Am7
    ]
    bass_notes = [87.31, 98.00, 82.41, 110.00]

    num_bars = int(math.ceil(duration_sec / bar_sec))
    for b in range(num_bars):
        b_start = int(b * bar_sec * sr)
        b_end = min(n_samples, int((b + 1) * bar_sec * sr))
        if b_start >= n_samples:
            break
        lt = np.arange(b_end - b_start, dtype=np.float32) / sr
        chord = chords[b % len(chords)]

        # Warm electric piano chord envelope
        env = (1.0 - np.exp(-lt * 22.0)) * np.exp(-lt * 0.55)
        pad = np.zeros_like(lt)
        for idx, freq in enumerate(chord):
            # Subtle Rhodes-style fundamental + soft 2nd harmonic + gentle tremolo
            trem = 1.0 + 0.08 * np.sin(2.0 * np.pi * 3.5 * lt + idx)
            pad += (0.7 * np.sin(2.0 * np.pi * freq * lt) +
                    0.22 * np.sin(2.0 * np.pi * freq * 2.0 * lt) * np.exp(-lt * 2.5)) * trem
        bgm[b_start:b_end] += pad * env * 0.14

        # Soft warm bass pulsing on beat 1 & beat 3
        bf = bass_notes[b % len(bass_notes)]
        for beat_offset in [0.0, 2.0 * beat_sec]:
            bs = b_start + int(beat_offset * sr)
            be = min(b_end, bs + int(1.6 * beat_sec * sr))
            if bs < be:
                bt = np.arange(be - bs, dtype=np.float32) / sr
                benv = (1.0 - np.exp(-bt * 40.0)) * np.exp(-bt * 2.8)
                bgm[bs:be] += np.sin(2.0 * np.pi * bf * bt) * benv * 0.22

        # Light gentle kick on beat 1 & 3, crisp soft hat on offbeats
        for beat_i in range(4):
            ks = b_start + int(beat_i * beat_sec * sr)
            if beat_i in (0, 2):
                ke = min(b_end, ks + int(0.16 * sr))
                if ks < ke:
                    kt = np.arange(ke - ks, dtype=np.float32) / sr
                    f_sweep = 95.0 * np.exp(-kt * 26.0) + 42.0
                    phase = 2.0 * np.pi * np.cumsum(f_sweep) / sr
                    bgm[ks:ke] += np.sin(phase) * np.exp(-kt * 22.0) * 0.16
            # Soft shaker/hat on offbeat
            hs = b_start + int((beat_i + 0.5) * beat_sec * sr)
            he = min(b_end, hs + int(0.045 * sr))
            if hs < he:
                ht = np.arange(he - hs, dtype=np.float32) / sr
                rng = np.random.default_rng(b * 17 + beat_i)
                noise = rng.standard_normal(he - hs).astype(np.float32)
                # Simple high-pass via diff
                hp = np.diff(noise, prepend=0.0)
                bgm[hs:he] += hp * np.exp(-ht * 65.0) * 0.032

    # Gentle warm whoosh SFX at each scene transition
    rng_w = np.random.default_rng(42)
    for idx, st in enumerate(scene_starts):
        if idx == 0:
            continue
        ws = max(0, int((st - 0.12) * sr))
        we = min(n_samples, ws + int(0.28 * sr))
        if ws < we:
            wt = np.arange(we - ws, dtype=np.float32) / sr
            wenv = np.sin(np.pi * wt / 0.28) ** 2
            # Soft musical chime swoosh
            chime = (np.sin(2.0 * np.pi * (440 + 220 * (wt / 0.28)) * wt) * 0.5 +
                     np.sin(2.0 * np.pi * (660 + 220 * (wt / 0.28)) * wt) * 0.3)
            bgm[ws:we] += chime * wenv * 0.09

    # Smooth fade in / fade out
    fade_in = min(n_samples, int(0.4 * sr))
    fade_out = min(n_samples, int(1.0 * sr))
    bgm[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    bgm[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    return bgm


def write_wav(path: str, audio: np.ndarray, sr: int = SAMPLE_RATE):
    clipped = np.clip(audio, -0.98, 0.98)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())


def build_caption_chunks(words: list, max_words: int = 5, max_chars: int = 34):
    """Group word-boundary timings into crisp, punchy TikTok caption chunks."""
    chunks = []
    cur = []
    cur_len = 0
    for w in words:
        wlen = len(w["text"])
        if cur and (len(cur) >= max_words or cur_len + 1 + wlen > max_chars):
            chunks.append({
                "start_ms": cur[0]["start_ms"],
                "end_ms": cur[-1]["end_ms"],
                "words": cur,
            })
            cur = [w]
            cur_len = wlen
        else:
            cur.append(w)
            cur_len += (1 if cur_len > 0 else 0) + wlen
    if cur:
        chunks.append({
            "start_ms": cur[0]["start_ms"],
            "end_ms": cur[-1]["end_ms"],
            "words": cur,
        })
    return chunks


def render_episode(episode_json_path: str, rate_override: str = None):
    ep_path = Path(episode_json_path).resolve()
    base_dir = ep_path.parent.parent
    out_dir = base_dir / "output"
    preview_dir = out_dir / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    with open(ep_path, "r", encoding="utf-8") as f:
        ep = json.load(f)

    ep_id = ep["episode_id"]
    voice = ep.get("voice", "id-ID-ArdiNeural")
    voice_rate = rate_override if rate_override else ep.get("voice_rate", "+0%")
    voice_pitch = ep.get("voice_pitch", "+0Hz")
    scenes = ep["scenes"]

    print(f"[1/4] Synthesizing Indonesian Neural Voiceover ({voice}) for {len(scenes)} scenes...")
    tmpdir = Path(tempfile.mkdtemp(prefix="pov_jogja_"))

    scene_timings = []
    all_words = []
    vo_segments = []
    cur_time_sec = 0.25  # Small gentle intro breath
    vo_segments.append(np.zeros(int(cur_time_sec * SAMPLE_RATE), dtype=np.float32))

    async def run_all_tts():
        nonlocal cur_time_sec
        for idx, sc in enumerate(scenes):
            mp3_file = str(tmpdir / f"scene_{idx}.mp3")
            words = await synthesize_scene_tts(sc["narration"], voice, voice_rate, voice_pitch, mp3_file)
            pcm = decode_mp3_to_float(mp3_file, SAMPLE_RATE)
            dur_sec = len(pcm) / SAMPLE_RATE

            start_sec = cur_time_sec
            # Shift word timestamps to global timeline
            for w in words:
                all_words.append({
                    "text": w["text"],
                    "start_ms": w["start_ms"] + start_sec * 1000.0,
                    "end_ms": w["end_ms"] + start_sec * 1000.0,
                })

            vo_segments.append(pcm)
            gap = OUTRO_PAD_SEC if idx == len(scenes) - 1 else SCENE_GAP_SEC
            vo_segments.append(np.zeros(int(gap * SAMPLE_RATE), dtype=np.float32))

            end_sec = start_sec + dur_sec + gap
            scene_timings.append({
                "index": idx,
                "scene": sc,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "voice_dur_sec": dur_sec,
            })
            cur_time_sec = end_sec
            print(f"  - Scene {idx+1} ({sc['type']}): {dur_sec:.2f}s ({len(words)} words)")

    asyncio.run(run_all_tts())

    total_duration = cur_time_sec
    total_frames = int(math.ceil(total_duration * FPS))
    print(f"Total video duration: {total_duration:.2f}s ({total_frames} frames @ {FPS}fps)")

    # Build full voiceover & lip-sync envelope
    vo_full = np.concatenate(vo_segments)
    # Normalize voiceover cleanly
    vo_peak = np.max(np.abs(vo_full)) + 1e-6
    vo_full = vo_full / vo_peak * 0.90

    # Compute per-frame RMS amplitude envelope for Mas POV lip-sync
    samples_per_frame = SAMPLE_RATE / FPS
    frame_amps = []
    for fi in range(total_frames):
        s0 = int(fi * samples_per_frame)
        s1 = min(len(vo_full), int((fi + 1) * samples_per_frame))
        if s0 < s1:
            rms = float(np.sqrt(np.mean(vo_full[s0:s1] ** 2)))
            amp = min(1.0, rms * 4.2)
        else:
            amp = 0.0
        frame_amps.append(amp)

    # Smooth lip-sync envelope lightly so mouth motion looks natural & fluid
    smoothed_amps = []
    prev = 0.0
    for a in frame_amps:
        val = prev * 0.35 + a * 0.65
        smoothed_amps.append(val)
        prev = val

    print("[2/4] Generating copyright-free Lo-Fi Roadtrip BGM & mixing master audio...")
    scene_starts = [st["start_sec"] for st in scene_timings]
    bgm = generate_lofi_bgm(len(vo_full) / SAMPLE_RATE, scene_starts, SAMPLE_RATE)
    min_len = min(len(vo_full), len(bgm))
    mixed = vo_full[:min_len] * 0.94 + bgm[:min_len] * 0.24
    master_wav = str(tmpdir / "master_audio.wav")
    write_wav(master_wav, mixed, SAMPLE_RATE)

    # Build karaoke caption chunks
    caption_chunks = build_caption_chunks(all_words, max_words=5, max_chars=32)

    def get_caption_chunk(t_ms: float):
        for ch in caption_chunks:
            if ch["start_ms"] - 80 <= t_ms <= ch["end_ms"] + 260:
                return ch
        return None

    def get_scene_at(t_sec: float):
        for st in scene_timings:
            if st["start_sec"] <= t_sec < st["end_sec"]:
                return st
        return scene_timings[-1]

    # Pick 1 preview frame index near middle of each scene for visual QA
    preview_frames = {}
    for st in scene_timings:
        mid_t = st["start_sec"] + st["voice_dur_sec"] * 0.55
        preview_frames[int(mid_t * FPS)] = st["index"] + 1

    print(f"[3/4] Rendering {total_frames} frames (1080x1920 @ {FPS}fps) via Chrome Canvas -> FFmpeg...")
    out_mp4 = str(out_dir / f"{ep_id}.mp4")

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-v", "warning",
        "-thread_queue_size", "64",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "pipe:0",
        "-i", master_wav,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-shortest",
        "-movflags", "+faststart",
        out_mp4
    ]
    ff_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    animator_url = (base_dir / "animator.html").as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(animator_url, wait_until="load")

        for fi in range(total_frames):
            t_sec = fi / FPS
            t_ms = t_sec * 1000.0
            st = get_scene_at(t_sec)
            local_t = max(0.0, t_sec - st["start_sec"])

            state = {
                "t": t_sec,
                "totalDuration": total_duration,
                "scene": st["scene"],
                "sceneLocalT": local_t,
                "sceneIndex": st["index"],
                "amp": smoothed_amps[fi],
                "account": ep.get("account", "@pov_jogja_solo"),
                "badge": ep.get("badge", "INFO JOGJA - SOLO"),
                "captionChunk": get_caption_chunk(t_ms),
                "currentTimeMs": t_ms,
            }

            data_url = page.evaluate(
                """(st) => {
                    window.renderFrame(st);
                    return document.getElementById('stage').toDataURL('image/jpeg', 0.92);
                }""",
                state
            )
            jpg_bytes = base64.b64decode(data_url.split(",", 1)[1])
            ff_proc.stdin.write(jpg_bytes)

            if fi in preview_frames:
                sc_num = preview_frames[fi]
                png_url = page.evaluate("() => document.getElementById('stage').toDataURL('image/png')")
                png_bytes = base64.b64decode(png_url.split(",", 1)[1])
                (preview_dir / f"{ep_id}_scene{sc_num}.png").write_bytes(png_bytes)

            if (fi + 1) % 200 == 0 or fi == total_frames - 1:
                print(f"  [{ep_id}] Rendered {fi + 1}/{total_frames} frames ({(fi + 1) * 100 / total_frames:.1f}%)", flush=True)

        browser.close()

    ff_proc.stdin.close()
    ret = ff_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")

    # Write ready-to-copy TikTok caption file
    print(f"[4/4] Writing TikTok caption & posting guide for {ep_id}...", flush=True)
    cap = ep["tiktok_caption"]
    sched = ep.get("schedule_wib", "19:00 WIB")
    pin_comment = cap.get("pinned_comment", "")
    caption_text = (
        f"=== CAPTION TIKTOK SIAP COPY-PASTE ({ep_id}) ===\n"
        f"Jadwal Upload Disarankan: {sched}\n"
        f"Tag Lokasi: Yogyakarta / Jalan Jogja-Solo\n\n"
        f"{cap['hook_line']}\n\n"
        f"{cap['body']}\n\n"
        f"{cap['hashtags']}\n\n"
        f"=== KOMENTAR PERTAMA UNTUK DI-PIN ===\n"
        f"{pin_comment}\n"
    )
    cap_file = out_dir / f"{ep_id}_caption_tiktok.txt"
    cap_file.write_text(caption_text, encoding="utf-8")

    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"DONE! Video ready: {out_mp4} ({size_mb:.2f} MB)")
    print(f"Caption ready: {cap_file}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 render_video.py episodes/<episode>.json [voice_rate]")
        sys.exit(1)
    rate_arg = sys.argv[2] if len(sys.argv) >= 3 and sys.argv[2].strip() else None
    render_episode(sys.argv[1], rate_override=rate_arg)
