"""Pendeteksi bidikan: membaca video lalu mencari potongan (cut, jump cut, fade). Dipakai dalang/ritme.py.

Diambil dari skill capture-style (scripts/measure_style.py), yang bagian ini diadaptasi dari rea-video
(https://github.com/JuneYaooo/rea-video), Copyright 2026 JuneYaooo, Apache License 2.0 (dalang/LISENSI-APACHE-2.0.txt).
Diubah di sini: hanya fungsi untuk menghitung bidikan yang disertakan, dan galat menjadi ValueError.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

THUMB_W = 96
FLAT_STD = 8.0
JUMP_MIN_CHANGED, JUMP_RATIO, JUMP_QUIET, JUMP_MIN_RETURN = 0.17, 2.5, 2, 0.7
SHORT_SHOT_S = 0.12
MIN_SHOT_S = 0.35
CUT_THRESHOLD = 0.30


def _rate(value: str | None) -> float:
    try:
        num, den = str(value).split("/")
        return float(num) / float(den) if float(den) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0:
        raise ValueError(f"ffprobe tidak bisa membaca {path.name}: {out.stderr.strip()[-200:]}")
    data = json.loads(out.stdout)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if video is None:
        raise ValueError(f"{path.name} tidak berisi video")
    width, height = int(video["width"]), int(video["height"])
    rotation = 0
    for side in video.get("side_data_list", []) or []:
        if "rotation" in side:
            rotation = int(float(side["rotation"]))
    rotation = rotation or int(float((video.get("tags") or {}).get("rotate", 0) or 0))
    if abs(rotation) % 180 == 90:
        width, height = height, width
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1"
    fps = _rate(rate) or _rate(video.get("r_frame_rate")) or 30.0
    if fps > 60:  # slow-motion and high-rate captures: analyse at 60
        rate, fps = "60/1", 60.0
    duration = float((data.get("format") or {}).get("duration") or video.get("duration") or 0.0)
    return {"width": width, "height": height, "fps": round(fps, 3), "rate": rate, "duration": round(duration, 3),
            "audio": audio is not None, "video_codec": video.get("codec_name")}


def scaled_size(info: dict, width: int) -> tuple[int, int]:
    height = max(2, int(round(width * info["height"] / info["width"] / 2.0)) * 2)
    return width, height


def read_frames(path: Path, info: dict, width: int, start: float, duration: float | None, select: list[int] | None = None):
    """Yield BGR frames at a constant rate (the source's), scaled to `width`. With `select`, only those frame numbers."""
    w, h = scaled_size(info, width)
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    # Frames are picked here, not with an FFmpeg select expression: a select with more than about 100
    # eq() terms fails to parse ("Cannot allocate memory"), which silently dropped pass 2 on fast-cut videos.
    vf = f"fps={info['rate']},scale={w}:{h}:flags=area"
    cmd += ["-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    wanted = set(select) if select is not None else None
    last = max(wanted) if wanted else None
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = w * h * 3
    i = 0
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            if wanted is None or i in wanted:
                yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            i += 1
            if last is not None and i > last:
                break
    finally:
        proc.stdout.close()
        proc.wait()
        if proc.returncode not in (0, None, -13) and wanted is None:
            print(f"ffmpeg exited {proc.returncode} while reading {path}", file=sys.stderr)


def _hist(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [16, 4, 4], [0, 180, 0, 256, 0, 256])
    cv2.normalize(h, h, alpha=1.0, norm_type=cv2.NORM_L1)
    return h.flatten().astype(np.float32)


def build_track(frames) -> dict:
    hist_d, pix_d, chg, luma, thumbs = [], [], [], [], []
    prev_h = prev_g = prev_c = None
    for bgr in frames:
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        h = _hist(bgr)
        if prev_h is None:
            hist_d.append(0.0)
            pix_d.append(0.0)
            chg.append(0.0)
        else:
            d = np.abs(g - prev_g)
            hist_d.append(float(cv2.compareHist(prev_h, h, cv2.HISTCMP_BHATTACHARYYA)))
            pix_d.append(float(d.mean() / 255.0))
            thr = max(6.0, 0.35 * float(min(g.std(), prev_g.std())))
            if g.std() < FLAT_STD or prev_g.std() < FLAT_STD:
                dc = np.abs(bgr.astype(np.float32) - prev_c).max(axis=2)
                chg.append(float((dc > thr).mean()))
            else:
                chg.append(float((d > thr).mean()))
        luma.append(float(g.mean()))
        thumbs.append(g.astype(np.uint8))
        prev_h, prev_g, prev_c = h, g, bgr.astype(np.float32)
    return {"hist_dist": np.array(hist_d), "pix_diff": np.array(pix_d), "changed": np.array(chg),
            "luma": np.array(luma), "thumbs": thumbs}


def _local_median(x: np.ndarray, radius: int) -> np.ndarray:
    out = np.empty_like(x)
    n = len(x)
    for i in range(n):
        lo, hi = max(0, i - radius), min(n, i + radius + 1)
        window = np.concatenate([x[lo:i], x[i + 1:hi]]) if hi - lo > 1 else x[lo:hi]
        out[i] = np.median(window) if len(window) else 0.0
    return out


def _returns(thumbs: list, i: int, span: int = 4) -> float:
    n = len(thumbs)
    if i < 1 or i + 1 >= n:
        return 1.0
    cur = thumbs[i].astype(np.float32)
    first = float(np.abs(cur - thumbs[i - 1].astype(np.float32)).mean()) + 1e-6
    best = float("inf")
    for j in range(max(0, i - 3), i):
        a = thumbs[j].astype(np.float32)
        jump = float(np.abs(cur - a).mean()) + 1e-6
        if jump < 0.2 * first:
            continue
        later = min(float(np.abs(thumbs[k].astype(np.float32) - a).mean()) for k in range(i + 1, min(n, i + 1 + span)))
        best = min(best, later / jump)
    return best if best != float("inf") else 1.0


def _brief_flash(track: dict, i: int) -> bool:
    luma = track["luma"]
    pre = float(luma[max(0, i - 3):i].min())
    rise = float(luma[i]) - pre
    if rise <= 5.0 or i + 2 >= len(luma):
        return False
    return float(luma[i + 2]) - pre < 0.5 * rise and _returns(track["thumbs"], i) < 0.6


def _back_to_before(thumbs: list, i: int) -> bool:
    if i < 3:
        return False
    cur = thumbs[i].astype(np.float32)
    first = float(np.abs(cur - thumbs[i - 1].astype(np.float32)).mean())
    if first < 0.5:
        return False
    return min(float(np.abs(cur - thumbs[j].astype(np.float32)).mean()) for j in (i - 3, i - 2)) < 0.3 * first


def _jump_cut(track: dict, i: int) -> bool:
    c, d = track["changed"], track["pix_diff"]
    n = len(c)
    if i < 4 or i + 4 > n or c[i] < JUMP_MIN_CHANGED:
        return False
    side_c = max(float(np.median(c[max(0, i - 6):i])), float(np.median(c[i + 1:i + 7])))
    side_d = max(float(np.median(d[max(0, i - 6):i])), float(np.median(d[i + 1:i + 7])))
    if c[i] < JUMP_RATIO * (side_c + 0.02) or d[i] < 2.0 * (side_d + 0.004):
        return False
    near = np.concatenate([c[i - JUMP_QUIET:i], c[i + 1:i + 1 + JUMP_QUIET]])
    if float(near.max()) > 0.5 * float(c[i]):
        return False
    return _returns(track["thumbs"], i) >= JUMP_MIN_RETURN


def _flash(luma: np.ndarray, start: int, end: int, fps: float) -> float:
    if start < 1 or end - start < 3:
        return 0.0
    before = float(np.median(luma[max(0, start - 3):start]))
    settle = float(np.median(luma[start + 1:end][-max(1, min(end - start - 1, int(fps))):]))
    jump = float(luma[start]) - max(before, settle)
    if jump < 40:
        return 0.0
    k = start
    while k + 1 < end and luma[k + 1] - settle > 0.2 * jump:
        k += 1
    if k == start or k - start > fps * 1.5:
        return 0.0
    return (k + 1 - start) / fps


def detect_shots(track: dict, fps: float) -> list[dict]:
    n = len(track["luma"])
    if n == 0:
        return []
    score = 0.6 * track["hist_dist"] + 0.4 * np.clip(track["pix_diff"] * 4.0, 0, 1)
    score[0] = 0.0
    radius = max(4, int(round(fps * 0.5)))
    base = _local_median(score, radius)
    chg = track["changed"]
    chg_base = _local_median(chg, radius)
    boundaries: dict[int, tuple[str, float]] = {}

    # 1) hard cuts and jump cuts: a spike well above local activity
    for i in range(1, n):
        s = score[i]
        strong = s > CUT_THRESHOLD and s > base[i] * 2.5 + 0.06 and chg[i] > 0.25
        relative = chg[i] > 0.45 and chg[i] > chg_base[i] * 3 + 0.2 and s > base[i] * 4 + 0.03
        still_swap = (s > CUT_THRESHOLD and track["hist_dist"][i] > 0.25 and chg[i] > 0.18 and chg_base[i] < 0.01
                      and s > base[i] * 5 + 0.1 and i >= 3 and float(track["pix_diff"][i - 3:i].max()) < 1e-3)
        jump = _jump_cut(track, i)
        if strong or relative or still_swap or jump:
            # a flash or a one- or two-frame glitch: the picture comes back, so nothing was cut
            if _brief_flash(track, i) or _back_to_before(track["thumbs"], i):
                continue
            same_take = jump and track["hist_dist"][i] < 0.4 and chg[i] < 0.5
            boundaries[i] = ("jump" if same_take else "cut", float(max(s, chg[i])))

    # 2) fades through black or white: luma dips to an extreme and comes back
    luma = track["luma"]
    lo_l = min(10.0, float(np.percentile(luma, 50)) * 0.35)
    dark = (luma < lo_l) | (luma > 248)
    i = 0
    while i < n:
        if dark[i]:
            j = i
            while j < n and dark[j]:
                j += 1
            flat = min(float(track["thumbs"][k].std()) for k in range(i, j)) < 4.0
            if 0 < i and j < n and (j - i) <= fps * 2.5 and flat and not any(abs(j - b) < radius for b in boundaries):
                boundaries[j] = ("fade", 0.5)
            i = j
        else:
            i += 1

    # assemble shots, enforcing a minimum length; a very short shot survives between two clean hard cuts
    def clean(b: int) -> bool:
        kind, strength = boundaries[b]
        return kind in ("cut", "jump") and strength >= 0.35

    min_len = max(1, int(round(MIN_SHOT_S * fps)))
    short_len = max(1, int(round(SHORT_SHOT_S * fps)))
    kept: list[int] = []
    for b in sorted(boundaries):
        prev = kept[-1] if kept else 0
        gap = b - prev
        if gap >= min_len or (gap >= short_len and clean(b) and (not kept or clean(prev))
                              and float(chg[prev + 1:b].max(initial=0.0)) < 0.3):
            kept.append(b)
        elif kept and boundaries[b][1] > boundaries[prev][1] and b - (kept[-2] if len(kept) > 1 else 0) >= short_len:
            kept[-1] = b
    if kept and n - kept[-1] < min_len:
        kept.pop()
    shots, start, kind = [], 0, "start"
    for b in kept + [n]:
        shot = {"index": len(shots) + 1, "start_frame": start, "end_frame": b, "transition_in": kind}
        if kind == "cut" and _flash(luma, start, b, fps):
            shot["transition_in"] = "flash"
        shots.append(shot)
        if b < n:
            kind = boundaries[b][0]
        start = b
    return shots
