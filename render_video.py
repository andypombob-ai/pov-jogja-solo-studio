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


TURN_GAP_SEC = 0.22
SCENE_GAP_SEC_V3 = 0.30
OUTRO_PAD_SEC_V3 = 0.55


def generate_evening_ambience(duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """
    Generate very soft warm Javanese evening breeze + gentle distant cricket shimmer
    so the conversational V3 audio feels grounded and alive (100% copyright-free).
    """
    n_samples = int(math.ceil(duration_sec * sr))
    rng = np.random.default_rng(2027)
    t = np.arange(n_samples, dtype=np.float32) / sr

    # Soft warm breeze via heavily smoothed pink-ish noise
    raw = rng.standard_normal(n_samples).astype(np.float32)
    kernel = np.ones(180, dtype=np.float32) / 180.0
    breeze = np.convolve(raw, kernel, mode="same")
    breeze *= (0.65 + 0.35 * np.sin(2.0 * np.pi * 0.14 * t))
    breeze /= (np.max(np.abs(breeze)) + 1e-6)

    # Very subtle distant cricket chirp pulse (~4.1 kHz soft harmonic shimmer)
    env_slow = np.clip(np.sin(2.0 * np.pi * 0.45 * t), 0.0, 1.0) ** 2
    env_pulse = np.clip(np.sin(2.0 * np.pi * 14.0 * t), 0.0, 1.0)
    crickets = np.sin(2.0 * np.pi * 4120.0 * t) * env_slow * env_pulse * 0.10

    amb = breeze * 0.72 + crickets * 0.28
    fade_in = min(n_samples, int(0.6 * sr))
    fade_out = min(n_samples, int(1.0 * sr))
    amb[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    amb[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    return amb


def align_punctuation_to_words(words: list, source_text: str) -> list:
    """Attach natural Indonesian punctuation from source_text onto edge-tts WordBoundary tokens."""
    tokens = source_text.split()
    t_idx = 0
    out = []
    for w in words:
        w_clean = w["text"].strip()
        w_low = "".join(ch for ch in w_clean.lower() if ch.isalnum())
        display = w_clean
        for look in range(t_idx, min(len(tokens), t_idx + 4)):
            tok = tokens[look]
            tok_low = "".join(ch for ch in tok.lower() if ch.isalnum())
            if tok_low == w_low and w_low:
                # Preserve exact casing & trailing punctuation from script
                display = tok
                t_idx = look + 1
                break
        out.append({
            "text": display,
            "start_ms": w["start_ms"],
            "end_ms": w["end_ms"],
            "speaker": w.get("speaker", "Mas POV"),
        })
    return out


def build_caption_chunks_v3(words: list, max_words: int = 6, max_chars: int = 38):
    """Group sentence-case dialogue words into natural chunks breaking on speaker change or sentence end."""
    chunks = []
    cur = []
    cur_len = 0
    cur_speaker = None
    for w in words:
        wlen = len(w["text"])
        spk = w.get("speaker", "Mas POV")
        spk_changed = cur_speaker is not None and spk != cur_speaker
        if cur and (spk_changed or len(cur) >= max_words or cur_len + 1 + wlen > max_chars):
            chunks.append({
                "start_ms": cur[0]["start_ms"],
                "end_ms": cur[-1]["end_ms"],
                "speaker": cur_speaker,
                "words": cur,
            })
            cur = [w]
            cur_len = wlen
            cur_speaker = spk
        else:
            cur.append(w)
            cur_len += (1 if cur_len > 0 else 0) + wlen
            cur_speaker = spk
        if w["text"].endswith((".", "?", "!")):
            chunks.append({
                "start_ms": cur[0]["start_ms"],
                "end_ms": cur[-1]["end_ms"],
                "speaker": cur_speaker,
                "words": cur,
            })
            cur = []
            cur_len = 0
            cur_speaker = None
    if cur:
        chunks.append({
            "start_ms": cur[0]["start_ms"],
            "end_ms": cur[-1]["end_ms"],
            "speaker": cur_speaker,
            "words": cur,
        })
    return chunks


def render_episode_v3_anime(ep: dict, ep_path: Path, rate_override: str = None):
    base_dir = ep_path.parent.parent
    out_dir = base_dir / "output"
    preview_dir = out_dir / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    ep_id = ep["episode_id"]
    default_voice = ep.get("voice", "id-ID-ArdiNeural")
    default_rate = rate_override if rate_override else ep.get("voice_rate", "+0%")
    default_pitch = ep.get("voice_pitch", "+0Hz")
    scenes = ep["scenes"]

    print(f"[1/4] [V3 Anime] Synthesizing multi-speaker dialogue for {len(scenes)} scenes...")
    tmpdir = Path(tempfile.mkdtemp(prefix="pov_jogja_v3_"))

    scene_timings = []
    all_words = []
    vo_segments = []
    speaker_timeline = []
    cur_time_sec = 0.25
    vo_segments.append(np.zeros(int(cur_time_sec * SAMPLE_RATE), dtype=np.float32))

    async def run_all_dialogue_tts():
        nonlocal cur_time_sec
        for s_idx, sc in enumerate(scenes):
            sc_start = cur_time_sec
            turns = sc.get("dialogue")
            if not turns:
                turns = [{
                    "speaker": "Mas POV",
                    "voice": default_voice,
                    "rate": default_rate,
                    "pitch": default_pitch,
                    "text": sc.get("narration", ""),
                }]

            sc_voice_dur = 0.0
            for t_idx, turn in enumerate(turns):
                spk = turn.get("speaker", "Mas POV")
                t_voice = turn.get("voice", default_voice)
                t_rate = rate_override if rate_override else turn.get("rate", default_rate)
                t_pitch = turn.get("pitch", default_pitch)
                t_text = turn["text"]

                mp3_file = str(tmpdir / f"scene_{s_idx}_turn_{t_idx}.mp3")
                raw_words = await synthesize_scene_tts(t_text, t_voice, t_rate, t_pitch, mp3_file)
                pcm = decode_mp3_to_float(mp3_file, SAMPLE_RATE)
                dur_sec = len(pcm) / SAMPLE_RATE

                turn_start = cur_time_sec
                for w in raw_words:
                    w["speaker"] = spk
                aligned_words = align_punctuation_to_words(raw_words, t_text)
                for w in aligned_words:
                    all_words.append({
                        "text": w["text"],
                        "start_ms": w["start_ms"] + turn_start * 1000.0,
                        "end_ms": w["end_ms"] + turn_start * 1000.0,
                        "speaker": spk,
                    })

                speaker_timeline.append((turn_start, turn_start + dur_sec + TURN_GAP_SEC, spk))
                vo_segments.append(pcm)
                cur_time_sec += dur_sec
                sc_voice_dur += dur_sec

                if t_idx < len(turns) - 1:
                    vo_segments.append(np.zeros(int(TURN_GAP_SEC * SAMPLE_RATE), dtype=np.float32))
                    cur_time_sec += TURN_GAP_SEC
                    sc_voice_dur += TURN_GAP_SEC

            gap = OUTRO_PAD_SEC_V3 if s_idx == len(scenes) - 1 else SCENE_GAP_SEC_V3
            vo_segments.append(np.zeros(int(gap * SAMPLE_RATE), dtype=np.float32))
            cur_time_sec += gap

            scene_timings.append({
                "index": s_idx,
                "scene": sc,
                "start_sec": sc_start,
                "end_sec": cur_time_sec,
                "voice_dur_sec": sc_voice_dur,
                "duration_sec": cur_time_sec - sc_start,
            })
            print(f"  - Scene {s_idx+1} ({sc['id']} | {len(turns)} turn): {sc_voice_dur:.2f}s (total {cur_time_sec - sc_start:.2f}s)")

    asyncio.run(run_all_dialogue_tts())

    total_duration = cur_time_sec
    total_frames = int(math.ceil(total_duration * FPS))
    print(f"Total V3 video duration: {total_duration:.2f}s ({total_frames} frames @ {FPS}fps)")

    vo_full = np.concatenate(vo_segments)
    vo_peak = np.max(np.abs(vo_full)) + 1e-6
    vo_full = vo_full / vo_peak * 0.92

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

    smoothed_amps = []
    prev = 0.0
    for a in frame_amps:
        val = prev * 0.35 + a * 0.65
        smoothed_amps.append(val)
        prev = val

    print("[2/4] [V3 Anime] Mixing crisp dialogue + subtle Lo-Fi mood + evening ambience...")
    scene_starts = [st["start_sec"] for st in scene_timings]
    bgm = generate_lofi_bgm(len(vo_full) / SAMPLE_RATE, scene_starts, SAMPLE_RATE)
    amb = generate_evening_ambience(len(vo_full) / SAMPLE_RATE, SAMPLE_RATE)
    min_len = min(len(vo_full), len(bgm), len(amb))
    mixed = vo_full[:min_len] * 0.96 + bgm[:min_len] * 0.11 + amb[:min_len] * 0.018
    master_wav = str(tmpdir / "master_audio_v3.wav")
    write_wav(master_wav, mixed, SAMPLE_RATE)

    caption_chunks = build_caption_chunks_v3(all_words, max_words=6, max_chars=38)

    def get_caption_chunk(t_ms: float):
        for ch in caption_chunks:
            if ch["start_ms"] - 60 <= t_ms <= ch["end_ms"] + 220:
                return ch
        return None

    def get_active_speaker(t_sec: float):
        for s0, s1, spk in speaker_timeline:
            if s0 <= t_sec < s1:
                return spk
        return "Mas POV"

    def get_scene_at(t_sec: float):
        for st in scene_timings:
            if st["start_sec"] <= t_sec < st["end_sec"]:
                return st
        return scene_timings[-1]

    # Encode all scene images as data URLs once before Playwright render loop
    image_map = {}
    for sc in scenes:
        img_path = base_dir / sc["image"]
        raw = img_path.read_bytes()
        mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        image_map[sc["id"]] = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    # Save preview PNG near ~45% into each scene (and one near 1.2s for location pin check on scene 1)
    preview_frames = {}
    for st in scene_timings:
        sample_t = st["start_sec"] + (1.4 if st["index"] == 0 else min(st["duration_sec"] * 0.55, 2.2))
        preview_frames[int(sample_t * FPS)] = st["index"] + 1

    print(f"[3/4] [V3 Anime] Rendering {total_frames} frames (1080x1920 @ {FPS}fps) via animator_v3.html -> FFmpeg...")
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

    animator_url = (base_dir / "animator_v3.html").as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(animator_url, wait_until="load")
        loaded_count = page.evaluate("(map) => window.preloadImages(map)", image_map)
        print(f"  Preloaded {loaded_count}/{len(image_map)} anime scene illustrations.")

        for fi in range(total_frames):
            t_sec = fi / FPS
            t_ms = t_sec * 1000.0
            st = get_scene_at(t_sec)
            idx = st["index"]
            prev_scene = scenes[idx - 1] if idx > 0 else None
            local_t = max(0.0, t_sec - st["start_sec"])

            state = {
                "t": t_sec,
                "totalDuration": total_duration,
                "scene": st["scene"],
                "prevScene": prev_scene,
                "sceneLocalT": local_t,
                "sceneDuration": st["duration_sec"],
                "sceneIndex": idx,
                "amp": smoothed_amps[fi],
                "account": ep.get("account", "@pov_jogja_solo"),
                "locationTag": st["scene"].get("location", ""),
                "captionChunk": get_caption_chunk(t_ms),
                "currentTimeMs": t_ms,
                "activeSpeaker": get_active_speaker(t_sec),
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

    print(f"[4/4] Writing TikTok + YouTube Shorts caption guide for {ep_id}...", flush=True)
    cap = ep["tiktok_caption"]
    yt = ep.get("youtube_shorts", {})
    sched = ep.get("schedule_wib", "19:00 WIB")
    pin_comment = cap.get("pinned_comment", "")
    caption_text = (
        f"=== CAPTION TIKTOK SIAP COPY-PASTE ({ep_id}) ===\n"
        f"Jadwal Upload Disarankan: {sched}\n"
        f"Tag Lokasi: Yogyakarta / Jalan Jogja-Solo\n"
        f"Catatan: Aktifkan label 'Konten yang dihasilkan AI' saat upload di TikTok/YouTube.\n\n"
        f"{cap['hook_line']}\n\n"
        f"{cap['body']}\n\n"
        f"{cap['hashtags']}\n\n"
        f"=== JUDUL YOUTUBE SHORTS (@POVJOGJASOLO) ===\n"
        f"{yt.get('title', ep.get('title', ''))}\n\n"
        f"=== DESKRIPSI YOUTUBE SHORTS ===\n"
        f"{cap['hook_line']}\n\n"
        f"{cap['body']}\n\n"
        f"{cap['hashtags']} #shorts #POVJOGJASOLO\n"
        f"Tags: {yt.get('tags', '')}\n\n"
        f"=== KOMENTAR PERTAMA UNTUK DI-PIN ===\n"
        f"{pin_comment}\n"
    )
    cap_file = out_dir / f"{ep_id}_caption_tiktok.txt"
    cap_file.write_text(caption_text, encoding="utf-8")

    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"DONE! V3 Anime Video ready: {out_mp4} ({size_mb:.2f} MB)")
    print(f"Caption ready: {cap_file}")


def render_episode_v4_anime(ep: dict, ep_path: Path, rate_override: str = None):
    base_dir = ep_path.parent.parent
    out_dir = base_dir / "output"
    preview_dir = out_dir / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    ep_id = ep["episode_id"]
    default_voice = ep.get("voice", "id-ID-ArdiNeural")
    default_rate = rate_override if rate_override else ep.get("voice_rate", "+3%")
    default_pitch = ep.get("voice_pitch", "-4Hz")
    scenes = ep["scenes"]

    print(f"[1/4] [V4 Moving Anime] Synthesizing multi-speaker dialogue for {len(scenes)} scenes...")
    tmpdir = Path(tempfile.mkdtemp(prefix="pov_jogja_v4_"))

    scene_timings = []
    all_words = []
    vo_segments = []
    speaker_timeline = []  # (start_sec, end_sec, speaker, explicit_pose)
    cur_time_sec = 0.22
    vo_segments.append(np.zeros(int(cur_time_sec * SAMPLE_RATE), dtype=np.float32))

    async def run_all_dialogue_tts():
        nonlocal cur_time_sec
        for s_idx, sc in enumerate(scenes):
            sc_start = cur_time_sec
            turns = sc.get("dialogue", [])
            sc_voice_dur = 0.0
            for t_idx, turn in enumerate(turns):
                spk = turn.get("speaker", "Mas Bagas")
                t_voice = turn.get("voice", default_voice)
                t_rate = rate_override if rate_override else turn.get("rate", default_rate)
                t_pitch = turn.get("pitch", default_pitch)
                t_text = turn["text"]

                mp3_file = str(tmpdir / f"scene_{s_idx}_turn_{t_idx}.mp3")
                raw_words = await synthesize_scene_tts(t_text, t_voice, t_rate, t_pitch, mp3_file)
                pcm = decode_mp3_to_float(mp3_file, SAMPLE_RATE)
                dur_sec = len(pcm) / SAMPLE_RATE

                turn_start = cur_time_sec
                for w in raw_words:
                    w["speaker"] = spk
                aligned_words = align_punctuation_to_words(raw_words, t_text)
                for w in aligned_words:
                    all_words.append({
                        "text": w["text"],
                        "start_ms": w["start_ms"] + turn_start * 1000.0,
                        "end_ms": w["end_ms"] + turn_start * 1000.0,
                        "speaker": spk,
                    })

                speaker_timeline.append((turn_start, turn_start + dur_sec, spk, turn.get("pose")))
                vo_segments.append(pcm)
                cur_time_sec += dur_sec
                sc_voice_dur += dur_sec

                if t_idx < len(turns) - 1:
                    vo_segments.append(np.zeros(int(TURN_GAP_SEC * SAMPLE_RATE), dtype=np.float32))
                    cur_time_sec += TURN_GAP_SEC
                    sc_voice_dur += TURN_GAP_SEC

            gap = OUTRO_PAD_SEC_V3 if s_idx == len(scenes) - 1 else 0.26
            vo_segments.append(np.zeros(int(gap * SAMPLE_RATE), dtype=np.float32))
            cur_time_sec += gap

            scene_timings.append({
                "index": s_idx,
                "scene": sc,
                "start_sec": sc_start,
                "end_sec": cur_time_sec,
                "voice_dur_sec": sc_voice_dur,
                "duration_sec": cur_time_sec - sc_start,
            })
            print(f"  - Scene {s_idx+1} ({sc['id']} | {sc['world']}): {sc_voice_dur:.2f}s")

    asyncio.run(run_all_dialogue_tts())

    total_duration = cur_time_sec
    total_frames = int(math.ceil(total_duration * FPS))
    print(f"Total V4 Moving Anime duration: {total_duration:.2f}s ({total_frames} frames @ {FPS}fps)")

    vo_full = np.concatenate(vo_segments)
    vo_peak = np.max(np.abs(vo_full)) + 1e-6
    vo_full = vo_full / vo_peak * 0.92

    samples_per_frame = SAMPLE_RATE / FPS

    def get_turn_at(t_sec: float):
        for s0, s1, spk, exp_pose in speaker_timeline:
            if s0 <= t_sec < s1:
                return s0, s1, spk, exp_pose
        return None

    # Compute separate per-frame RMS envelopes for Mas Bagas and Mas Danang
    raw_bagas = []
    raw_danang = []
    for fi in range(total_frames):
        t_sec = fi / FPS
        s0 = int(fi * samples_per_frame)
        s1 = min(len(vo_full), int((fi + 1) * samples_per_frame))
        amp = min(1.0, float(np.sqrt(np.mean(vo_full[s0:s1] ** 2))) * 4.5) if s0 < s1 else 0.0
        turn_info = get_turn_at(t_sec)
        if turn_info:
            spk_low = turn_info[2].lower()
            raw_bagas.append(amp if "bagas" in spk_low else 0.0)
            raw_danang.append(amp if "danang" in spk_low else 0.0)
        else:
            raw_bagas.append(0.0)
            raw_danang.append(0.0)

    def smooth_env(vals):
        out, prev = [], 0.0
        for v in vals:
            p = prev * 0.30 + v * 0.70
            out.append(0.0 if p < 0.03 else p)
            prev = p
        return out

    bagas_amps = smooth_env(raw_bagas)
    danang_amps = smooth_env(raw_danang)

    print("[2/4] [V4 Moving Anime] Mixing crisp dialogue + subtle Lo-Fi mood + evening ambience...")
    scene_starts = [st["start_sec"] for st in scene_timings]
    bgm = generate_lofi_bgm(len(vo_full) / SAMPLE_RATE, scene_starts, SAMPLE_RATE)
    amb = generate_evening_ambience(len(vo_full) / SAMPLE_RATE, SAMPLE_RATE)
    min_len = min(len(vo_full), len(bgm), len(amb))
    mixed = vo_full[:min_len] * 0.96 + bgm[:min_len] * 0.11 + amb[:min_len] * 0.018
    master_wav = str(tmpdir / "master_audio_v4.wav")
    write_wav(master_wav, mixed, SAMPLE_RATE)

    caption_chunks = build_caption_chunks_v3(all_words, max_words=6, max_chars=38)

    def get_caption_chunk(t_ms: float):
        for ch in caption_chunks:
            if ch["start_ms"] - 60 <= t_ms <= ch["end_ms"] + 220:
                return ch
        return None

    def get_scene_at(t_sec: float):
        for st in scene_timings:
            if st["start_sec"] <= t_sec < st["end_sec"]:
                return st
        return scene_timings[-1]

    def get_poses_at(t_sec: float):
        turn_info = get_turn_at(t_sec)
        if not turn_info:
            return "idle", "idle", "Mas Bagas"
        s0, s1, spk, exp_pose = turn_info
        dur = s1 - s0
        prog = t_sec - s0
        spk_low = spk.lower()
        if "bagas" in spk_low:
            if exp_pose in ("idle", "talk", "point"):
                bp = exp_pose
            else:
                # Switch gesture dynamically mid-turn for lively acting
                bp = "point" if (dur > 3.8 and prog > dur * 0.48) else "talk"
            return bp, "idle", spk
        else:
            if exp_pose in ("idle", "talk", "react"):
                dp = exp_pose
            else:
                dp = "react" if (dur > 3.8 and prog > dur * 0.45) else "talk"
            return "idle", dp, spk

    # Preload 6 rigged character PNG cutouts + rig_config.json
    char_dir = base_dir / "assets" / "characters_v4"
    rig_config = json.loads((char_dir / "rig_config.json").read_text(encoding="utf-8"))

    def encode_png(p: Path) -> str:
        return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")

    preload_payload = {
        "rigConfig": rig_config,
        "characters": {
            "bagas": {
                "idle": encode_png(char_dir / "bagas_idle.png"),
                "talk": encode_png(char_dir / "bagas_talk.png"),
                "point": encode_png(char_dir / "bagas_point.png"),
            },
            "danang": {
                "idle": encode_png(char_dir / "danang_idle.png"),
                "talk": encode_png(char_dir / "danang_talk.png"),
                "react": encode_png(char_dir / "danang_react.png"),
            },
        },
        "backgrounds": {},
    }

    preview_frames = {}
    for st in scene_timings:
        sample_t = st["start_sec"] + (1.5 if st["index"] == 0 else min(st["duration_sec"] * 0.55, 2.8))
        preview_frames[int(sample_t * FPS)] = st["index"] + 1

    print(f"[3/4] [V4 Moving Anime] Rendering {total_frames} frames (1080x1920 @ {FPS}fps) via animator_v4.html -> FFmpeg...")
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

    animator_url = (base_dir / "animator_v4.html").as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(animator_url, wait_until="load")
        page.evaluate("(payload) => window.preloadAssets(payload)", preload_payload)
        print("  Preloaded 6 rigged character sprites (Mas Bagas & Mas Danang) + rig_config.json.")

        for fi in range(total_frames):
            t_sec = fi / FPS
            t_ms = t_sec * 1000.0
            st = get_scene_at(t_sec)
            idx = st["index"]
            prev_scene = scenes[idx - 1] if idx > 0 else None
            local_t = max(0.0, t_sec - st["start_sec"])
            b_pose, d_pose, active_spk = get_poses_at(t_sec)

            state = {
                "t": t_sec,
                "totalDuration": total_duration,
                "scene": st["scene"],
                "prevScene": prev_scene,
                "sceneLocalT": local_t,
                "sceneDuration": st["duration_sec"],
                "sceneIndex": idx,
                "bagasAmp": bagas_amps[fi],
                "danangAmp": danang_amps[fi],
                "activeSpeaker": active_spk,
                "bagasPose": b_pose,
                "danangPose": d_pose,
                "account": ep.get("account", "@pov_jogja_solo"),
                "locationTag": st["scene"].get("location", ""),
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
            ff_proc.stdin.write(base64.b64decode(data_url.split(",", 1)[1]))

            if fi in preview_frames:
                sc_num = preview_frames[fi]
                png_url = page.evaluate("() => document.getElementById('stage').toDataURL('image/png')")
                (preview_dir / f"{ep_id}_scene{sc_num}.png").write_bytes(base64.b64decode(png_url.split(",", 1)[1]))

            if (fi + 1) % 200 == 0 or fi == total_frames - 1:
                print(f"  [{ep_id}] Rendered {fi + 1}/{total_frames} frames ({(fi + 1) * 100 / total_frames:.1f}%)", flush=True)

        browser.close()

    ff_proc.stdin.close()
    ret = ff_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")

    print(f"[4/4] Writing TikTok + YouTube Shorts caption guide for {ep_id}...", flush=True)
    cap = ep["tiktok_caption"]
    yt = ep.get("youtube_shorts", {})
    sched = ep.get("schedule_wib", "19:00 WIB")
    pin_comment = cap.get("pinned_comment", "")
    caption_text = (
        f"=== CAPTION TIKTOK SIAP COPY-PASTE ({ep_id}) ===\n"
        f"Jadwal Upload Disarankan: {sched}\n"
        f"Tag Lokasi: Yogyakarta / Jalan Jogja-Solo\n"
        f"Karakter: Mas Bagas & Mas Danang (100% Original @pov_jogja_solo)\n\n"
        f"{cap['hook_line']}\n\n"
        f"{cap['body']}\n\n"
        f"{cap['hashtags']}\n\n"
        f"=== JUDUL YOUTUBE SHORTS (@POVJOGJASOLO) ===\n"
        f"{yt.get('title', ep.get('title', ''))}\n\n"
        f"=== DESKRIPSI YOUTUBE SHORTS ===\n"
        f"{cap['hook_line']}\n\n"
        f"{cap['body']}\n\n"
        f"{cap['hashtags']} #shorts #POVJOGJASOLO\n"
        f"Tags: {yt.get('tags', '')}\n\n"
        f"=== KOMENTAR PERTAMA UNTUK DI-PIN ===\n"
        f"{pin_comment}\n"
    )
    cap_file = out_dir / f"{ep_id}_caption_tiktok.txt"
    cap_file.write_text(caption_text, encoding="utf-8")

    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"DONE! V4 Moving Anime Video ready: {out_mp4} ({size_mb:.2f} MB)")
    print(f"Caption ready: {cap_file}")


def render_episode_v5_colab_clips(ep: dict, ep_path: Path, rate_override: str = None):
    import cv2
    from PIL import Image, ImageDraw, ImageFont

    base_dir = ep_path.parent.parent
    out_dir = base_dir / "output"
    preview_dir = out_dir / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    ep_id = ep["episode_id"]
    job_dir_name = ep.get("colab_job_dir", ep_id)
    clips_dir = base_dir / "assets" / "colab_clips" / job_dir_name
    keyframes_dir = base_dir / "assets" / f"{job_dir_name}_keyframes"
    scenes = ep["scenes"]

    use_colab_clips = all((clips_dir / sc["clip_file"]).exists() for sc in scenes)
    if not use_colab_clips:
        missing_kf = [sc.get("keyframe", "") for sc in scenes if not (keyframes_dir / sc.get("keyframe", "")).exists()]
        if missing_kf:
            raise FileNotFoundError(
                f"Colab clips belum ada di {clips_dir} dan keyframe tidak lengkap di {keyframes_dir}: {missing_kf}"
            )
        print(f"[INFO] Colab clips belum ada — menggunakan mode V5 Cinematic Semi-Realistic Anime dari {keyframes_dir}")

    default_voice = ep.get("voice", "id-ID-ArdiNeural")
    default_rate = rate_override if rate_override else ep.get("voice_rate", "+3%")
    default_pitch = ep.get("voice_pitch", "-4Hz")

    mode_label = "V5 Colab AI Video" if use_colab_clips else "V5 Cinematic Semi-Realistic Anime"
    print(f"[1/4] [{mode_label}] Synthesizing multi-speaker dialogue for {len(scenes)} scenes...")
    tmpdir = Path(tempfile.mkdtemp(prefix="pov_jogja_v5_"))

    scene_timings = []
    all_words = []
    vo_segments = []
    cur_time_sec = 0.22
    vo_segments.append(np.zeros(int(cur_time_sec * SAMPLE_RATE), dtype=np.float32))

    async def run_all_dialogue_tts():
        nonlocal cur_time_sec
        for s_idx, sc in enumerate(scenes):
            sc_start = cur_time_sec
            turns = sc.get("dialogue", [])
            sc_voice_dur = 0.0
            for t_idx, turn in enumerate(turns):
                spk = turn.get("speaker", "Mas Bagas")
                t_voice = turn.get("voice", default_voice)
                t_rate = rate_override if rate_override else turn.get("rate", default_rate)
                t_pitch = turn.get("pitch", default_pitch)
                t_text = turn["text"]

                mp3_file = str(tmpdir / f"scene_{s_idx}_turn_{t_idx}.mp3")
                raw_words = await synthesize_scene_tts(t_text, t_voice, t_rate, t_pitch, mp3_file)
                pcm = decode_mp3_to_float(mp3_file, SAMPLE_RATE)
                dur_sec = len(pcm) / SAMPLE_RATE

                turn_start = cur_time_sec
                for w in raw_words:
                    w["speaker"] = spk
                aligned_words = align_punctuation_to_words(raw_words, t_text)
                for w in aligned_words:
                    all_words.append({
                        "text": w["text"],
                        "start_ms": w["start_ms"] + turn_start * 1000.0,
                        "end_ms": w["end_ms"] + turn_start * 1000.0,
                        "speaker": spk,
                    })

                vo_segments.append(pcm)
                cur_time_sec += dur_sec
                sc_voice_dur += dur_sec

                if t_idx < len(turns) - 1:
                    vo_segments.append(np.zeros(int(TURN_GAP_SEC * SAMPLE_RATE), dtype=np.float32))
                    cur_time_sec += TURN_GAP_SEC
                    sc_voice_dur += TURN_GAP_SEC

            gap = OUTRO_PAD_SEC_V3 if s_idx == len(scenes) - 1 else 0.26
            vo_segments.append(np.zeros(int(gap * SAMPLE_RATE), dtype=np.float32))
            cur_time_sec += gap

            scene_timings.append({
                "index": s_idx,
                "scene": sc,
                "start_sec": sc_start,
                "end_sec": cur_time_sec,
                "voice_dur_sec": sc_voice_dur,
            })

    asyncio.run(run_all_dialogue_tts())

    vo_full = np.concatenate(vo_segments)
    total_duration = len(vo_full) / SAMPLE_RATE
    total_frames = int(math.ceil(total_duration * FPS))

    # Compute per-frame RMS amplitude for audio-reactive UI
    samples_per_frame = SAMPLE_RATE / FPS
    frame_amps = []
    prev_amp = 0.0
    for fi in range(total_frames):
        s0 = int(fi * samples_per_frame)
        s1 = min(len(vo_full), int((fi + 1) * samples_per_frame))
        rms = float(np.sqrt(np.mean(vo_full[s0:s1] ** 2))) if s0 < s1 else 0.0
        amp = min(1.0, rms * 4.2)
        prev_amp = prev_amp * 0.35 + amp * 0.65
        frame_amps.append(prev_amp)

    print("[2/4] Generating Lo-Fi Roadtrip BGM & mixing master audio...")
    scene_starts = [st["start_sec"] for st in scene_timings]
    bgm = generate_lofi_bgm(total_duration, scene_starts, SAMPLE_RATE)
    min_len = min(len(vo_full), len(bgm))
    mixed = vo_full[:min_len] * 0.94 + bgm[:min_len] * 0.24
    master_wav = str(tmpdir / "master_audio.wav")
    write_wav(master_wav, mixed, SAMPLE_RATE)

    caption_chunks = build_caption_chunks(all_words, max_words=5, max_chars=32)

    def get_caption_chunk(t_ms: float):
        for ch in caption_chunks:
            if ch["start_ms"] - 80 <= t_ms <= ch["end_ms"] + 260:
                return ch
        return None

    scene_frames = []
    keyframe_imgs = []
    if use_colab_clips:
        for st in scene_timings:
            clip_path = str(clips_dir / st["scene"]["clip_file"])
            cap = cv2.VideoCapture(clip_path)
            frames = []
            while True:
                ok, frm = cap.read()
                if not ok:
                    break
                frm = cv2.resize(frm, (WIDTH, HEIGHT), interpolation=cv2.INTER_LANCZOS4)
                frames.append(frm)
            cap.release()
            if not frames:
                raise RuntimeError(f"Empty video clip: {clip_path}")
            # Forward-only smooth crossfade loop (NEVER reverse/rewind so cars & trains always move forward!)
            n_f = len(frames)
            fade_n = min(10, n_f // 4)
            if fade_n >= 2 and n_f > fade_n * 2:
                looped = list(frames[:-fade_n])
                for k in range(fade_n):
                    alpha = k / float(fade_n)
                    blended = cv2.addWeighted(frames[n_f - fade_n + k], 1.0 - alpha, frames[k], alpha, 0.0)
                    looped.append(blended)
                scene_frames.append(looped)
            else:
                scene_frames.append(frames)
    else:
        for st in scene_timings:
            kf_path = str(keyframes_dir / st["scene"]["keyframe"])
            kf = cv2.imread(kf_path)
            if kf is None:
                raise RuntimeError(f"Failed to load keyframe: {kf_path}")
            # Pre-scale slightly larger (1220x2168) for ultra-smooth Ken Burns subpixel pan/zoom
            kf_large = cv2.resize(kf, (1220, 2168), interpolation=cv2.INTER_LANCZOS4)
            keyframe_imgs.append(kf_large)

    # Pre-seed atmospheric particles per scene
    rng = np.random.default_rng(20261230)
    particles = [
        {
            "x": rng.uniform(0.05, 0.95),
            "y": rng.uniform(0.08, 0.85),
            "r": rng.uniform(2.5, 6.5),
            "vx": rng.uniform(-0.015, 0.015),
            "vy": rng.uniform(-0.04, -0.01),
            "phase": rng.uniform(0, 6.28),
        }
        for _ in range(28)
    ]

    try:
        font_bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        font_wm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    except Exception:
        font_bold = ImageFont.load_default()
        font_sub = font_bold
        font_wm = font_bold

    preview_frames = {}
    for st in scene_timings:
        mid_t = st["start_sec"] + st["voice_dur_sec"] * 0.52
        preview_frames[int(mid_t * FPS)] = st["index"] + 1

    print(f"[3/4] Compositing {total_frames} frames (1080x1920 @ {FPS}fps) -> FFmpeg...")
    out_mp4 = str(out_dir / f"{ep_id}.mp4")
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-v", "warning",
        "-thread_queue_size", "64",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "pipe:0",
        "-i", master_wav,
        "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        out_mp4,
    ]
    ff_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    def get_scene_at(t_sec: float):
        for st in scene_timings:
            if st["start_sec"] <= t_sec < st["end_sec"]:
                return st
        return scene_timings[-1]

    def render_ken_burns(idx: int, local_t: float, dur: float) -> np.ndarray:
        src = keyframe_imgs[idx]
        sh, sw = src.shape[:2]
        prog = min(1.0, max(0.0, local_t / max(1.0, dur)))
        # Smooth ease-in-out
        ease = 0.5 - 0.5 * math.cos(math.pi * prog)
        if idx % 2 == 0:
            zoom = 1.0 + 0.085 * ease
            dx = 0.5 + 0.025 * math.sin(local_t * 0.7)
            dy = 0.48 - 0.02 * ease
        else:
            zoom = 1.085 - 0.075 * ease
            dx = 0.5 - 0.025 * math.sin(local_t * 0.65)
            dy = 0.46 + 0.025 * ease
        crop_w = int(WIDTH / zoom * (sw / WIDTH))
        crop_h = int(HEIGHT / zoom * (sh / HEIGHT))
        # Clamp inside 1220x2168
        crop_w = min(sw, max(WIDTH, int(sw / zoom)))
        crop_h = min(sh, max(HEIGHT, int(sh / zoom)))
        x0 = int(max(0, min(sw - crop_w, (sw - crop_w) * dx)))
        y0 = int(max(0, min(sh - crop_h, (sh - crop_h) * dy)))
        crop = src[y0:y0 + crop_h, x0:x0 + crop_w]
        return cv2.resize(crop, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)

    # Precompute base pixel grid for fast Live2D-style character breathing & speaking nod
    base_y, base_x = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    mask_cache = {}

    def get_char_mask(cx_norm: float, cy_norm: float) -> np.ndarray:
        key = (round(cx_norm, 2), round(cy_norm, 2))
        if key not in mask_cache:
            cx_px = cx_norm * WIDTH
            cy_px = cy_norm * HEIGHT
            sx_r = WIDTH * 0.24
            sy_r = HEIGHT * 0.22
            m = np.exp(-(((base_x - cx_px) ** 2) / (2 * sx_r ** 2) + ((base_y - cy_px) ** 2) / (2 * sy_r ** 2))).astype(np.float32)
            mask_cache[key] = m
        return mask_cache[key]

    def apply_live_character_motion(bgr: np.ndarray, t_sec: float, amp: float, cx_norm: float, cy_norm: float) -> np.ndarray:
        m = get_char_mask(cx_norm, cy_norm)
        # Gentle breathing (0.42 Hz) + micro body sway + audio-reactive speaking nod
        dx = (2.8 * math.sin(t_sec * 1.9) + 1.6 * amp * math.sin(t_sec * 9.5))
        dy = (-3.4 * math.sin(t_sec * 2.6) - 4.8 * amp * abs(math.sin(t_sec * 11.0)))
        map_x = base_x - m * dx
        map_y = base_y - m * dy
        return cv2.remap(bgr, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    account = ep.get("account", "@pov_jogja_solo")
    badge = ep.get("badge", "CINEMATIC V5") if not use_colab_clips else ep.get("badge", "AI VIDEO V5")

    for fi in range(total_frames):
        t_sec = fi / FPS
        t_ms = t_sec * 1000.0
        st = get_scene_at(t_sec)
        s_idx = st["index"]
        local_t = max(0.0, t_sec - st["start_sec"])
        scene_dur = max(0.5, st["end_sec"] - st["start_sec"])
        amp = frame_amps[fi]

        if use_colab_clips:
            buf = scene_frames[s_idx]
            frame_idx = int(local_t * FPS) % len(buf)
            bgr = buf[frame_idx]
        else:
            bgr = render_ken_burns(s_idx, local_t, scene_dur)
            # Smooth 0.32s cross-dissolve from previous scene
            if s_idx > 0 and local_t < 0.32:
                prev_st = scene_timings[s_idx - 1]
                prev_bgr = render_ken_burns(s_idx - 1, prev_st["end_sec"] - prev_st["start_sec"], prev_st["end_sec"] - prev_st["start_sec"])
                alpha = local_t / 0.32
                bgr = cv2.addWeighted(bgr, alpha, prev_bgr, 1.0 - alpha, 0.0)
            cf = st["scene"].get("char_focus", [0.5, 0.56])
            bgr = apply_live_character_motion(bgr, t_sec, amp, cf[0], cf[1])

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb).convert("RGBA")
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Scene-aware living atmospheric effects (sunbeams, light streaks, steam, fireworks)
        loc_lower = st["scene"].get("location", "").lower()
        is_fireworks = "solo" in loc_lower or "cfn" in loc_lower or "kembang api" in loc_lower
        is_road = "tol" in loc_lower or "malioboro" in loc_lower or "jalan" in loc_lower or "odol" in loc_lower or "simpang" in loc_lower or "tugu" in loc_lower
        is_warm_food = "angkringan" in loc_lower or "warung" in loc_lower or "kuliner" in loc_lower or "soto" in loc_lower
        is_day_sun = not ("malam" in loc_lower or "cfn" in loc_lower or is_warm_food or is_fireworks)

        if is_day_sun:
            # Gentle drifting volumetric sunbeams
            beam_shift = 45.0 * math.sin(t_sec * 0.45)
            for bi in range(3):
                bx = 160 + bi * 290 + beam_shift
                alpha_b = int(18 + 10 * math.sin(t_sec * 0.9 + bi))
                draw.polygon([(bx, 0), (bx + 150, 0), (bx + 540, 1280), (bx + 360, 1280)], fill=(255, 244, 200, alpha_b))

        if is_road:
            # Subtle passing headlight/taillight bokeh streaks near lower-mid road area
            for li in range(5):
                prog_l = ((t_sec * (0.28 + li * 0.05) + li * 0.21) % 1.0)
                lx = int(prog_l * (WIDTH + 220) - 110) if li % 2 == 0 else int((1.0 - prog_l) * (WIDTH + 220) - 110)
                ly = 1020 + (li % 3) * 85
                lcol = (255, 235, 175, 75) if li % 2 == 0 else (255, 95, 95, 70)
                draw.rounded_rectangle([lx, ly, lx + 88, ly + 8], radius=4, fill=lcol)

        if is_warm_food:
            # Soft rising steam wisps
            for si in range(6):
                sp = ((t_sec * 0.35 + si * 0.17) % 1.0)
                sx_w = 430 + si * 48 + 18 * math.sin(t_sec * 2.1 + si)
                sy_w = 1080 - sp * 260
                sa = int(75 * math.sin(math.pi * sp))
                sr = 18 + sp * 16
                draw.ellipse([sx_w - sr, sy_w - sr, sx_w + sr, sy_w + sr], fill=(255, 248, 235, sa))

        if is_fireworks:
            # Animated bursting firework sparks in upper sky
            for fi_b in range(3):
                cycle = (t_sec * 0.65 + fi_b * 0.33) % 1.0
                cx_f = 230 + fi_b * 300
                cy_f = 290 + (fi_b % 2) * 120
                alpha_f = int(170 * max(0.0, 1.0 - cycle))
                fcol = [(255, 215, 90, alpha_f), (255, 130, 180, alpha_f), (120, 235, 255, alpha_f)][fi_b]
                for ray in range(12):
                    ang = ray * (2 * math.pi / 12) + fi_b
                    dist = 20 + cycle * 155
                    rx = cx_f + math.cos(ang) * dist
                    ry = cy_f + math.sin(ang) * dist + (cycle * cycle * 35)
                    draw.ellipse([rx - 4, ry - 4, rx + 4, ry + 4], fill=fcol)

        for pt in particles:
            px_f = ((pt["x"] + pt["vx"] * t_sec) % 1.0) * WIDTH
            py_f = ((pt["y"] + pt["vy"] * t_sec) % 0.88) * HEIGHT
            twinkle = 0.45 + 0.55 * math.sin(t_sec * 3.5 + pt["phase"])
            rad = pt["r"] * (1.2 if is_fireworks else 0.9)
            if is_fireworks:
                col_pt = (255, int(190 + 60 * twinkle), 90, int(150 * twinkle))
            elif "malam" in loc_lower or "malioboro" in loc_lower or is_warm_food:
                col_pt = (255, 225, 150, int(110 * twinkle))
            else:
                col_pt = (255, 245, 210, int(90 * twinkle))
            draw.ellipse([px_f - rad, py_f - rad, px_f + rad, py_f + rad], fill=col_pt)

        # Top location pill
        loc = st["scene"].get("location", "")
        if loc:
            bbox = draw.textbbox((0, 0), loc, font=font_sub)
            tw = bbox[2] - bbox[0]
            px = (WIDTH - tw - 74) // 2
            draw.rounded_rectangle([px, 92, px + tw + 74, 148], radius=26, fill=(15, 23, 42, 185), outline=(251, 146, 60, 210), width=2)
            draw.ellipse([px + 20, 110, px + 38, 128], fill=(251, 146, 60, 255))
            draw.ellipse([px + 25, 115, px + 33, 123], fill=(255, 255, 255, 255))
            draw.text((px + 48, 105), loc, font=font_sub, fill=(255, 255, 255, 245))

        # Top-left watermark + badge
        wm_txt = f"{account} • {badge}"
        wb_m = draw.textbbox((0, 0), wm_txt, font=font_wm)
        draw.rounded_rectangle([36, 34, 68 + (wb_m[2] - wb_m[0]), 78], radius=18, fill=(15, 23, 42, 170))
        draw.text((52, 43), wm_txt, font=font_wm, fill=(253, 186, 116, 245))

        # Bottom karaoke subtitle pill + audio-reactive speaker badge
        chunk = get_caption_chunk(t_ms)
        if chunk:
            words = chunk["words"]
            spk = chunk.get("speaker") or words[0].get("speaker", "Mas Bagas")
            spk_color = (251, 146, 60, 255) if "Bagas" in spk else (56, 189, 248, 255)
            amp = frame_amps[fi]
            sb = draw.textbbox((0, 0), spk, font=font_sub)
            sw = sb[2] - sb[0]
            sx = (WIDTH - sw - 76) // 2
            draw.rounded_rectangle([sx, 1472, sx + sw + 76, 1518], radius=16, fill=(15, 23, 42, 225), outline=spk_color, width=2)
            # 3 mini audio-reactive equalizer bars on left of speaker name
            for bi in range(3):
                bh = int(6 + (14 * amp * (0.6 + 0.4 * math.sin(t_sec * 18 + bi * 1.7))))
                bx_bar = sx + 16 + bi * 8
                by_mid = 1495
                draw.rounded_rectangle([bx_bar, by_mid - bh // 2, bx_bar + 5, by_mid + bh // 2], radius=2, fill=spk_color)
            draw.text((sx + 46, 1481), spk, font=font_sub, fill=spk_color)

            full_line = " ".join(w["text"] for w in words)
            lb = draw.textbbox((0, 0), full_line, font=font_bold)
            lw = lb[2] - lb[0]
            box_w = min(980, lw + 64)
            bx0 = (WIDTH - box_w) // 2
            draw.rounded_rectangle([bx0, 1528, bx0 + box_w, 1612], radius=24, fill=(15, 23, 42, 215))

            cur_x = (WIDTH - lw) // 2
            for w in words:
                wt = w["text"] + " "
                active = w["start_ms"] <= t_ms <= w["end_ms"] + 90
                col = (250, 204, 21, 255) if active else (248, 250, 252, 255)
                draw.text((cur_x, 1546), wt, font=font_bold, fill=col)
                wb = draw.textbbox((0, 0), wt, font=font_bold)
                cur_x += wb[2] - wb[0]

        composited = Image.alpha_composite(img, overlay).convert("RGB")
        out_bgr = cv2.cvtColor(np.array(composited), cv2.COLOR_RGB2BGR)
        ff_proc.stdin.write(out_bgr.tobytes())

        if fi in preview_frames:
            sc_num = preview_frames[fi]
            composited.save(preview_dir / f"{ep_id}_scene{sc_num}.png")

    ff_proc.stdin.close()
    ret = ff_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")

    print(f"[4/4] Writing TikTok caption & posting guide for {ep_id}...")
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


def render_episode(episode_json_path: str, rate_override: str = None):
    ep_path = Path(episode_json_path).resolve()
    base_dir = ep_path.parent.parent
    out_dir = base_dir / "output"
    preview_dir = out_dir / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    with open(ep_path, "r", encoding="utf-8") as f:
        ep = json.load(f)

    if ep.get("engine") == "v5_colab_clips":
        render_episode_v5_colab_clips(ep, ep_path, rate_override=rate_override)
        return

    if ep.get("engine") == "v4_anime":
        render_episode_v4_anime(ep, ep_path, rate_override=rate_override)
        return

    if ep.get("engine") == "v3_anime":
        render_episode_v3_anime(ep, ep_path, rate_override=rate_override)
        return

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
