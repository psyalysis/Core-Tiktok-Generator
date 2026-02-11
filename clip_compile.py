"""
Select clips from trimmed_clips/ and compile them into one video (cropping temporarily disabled).
Uses each clip's audio when available. Black screen + boom.mp3 between clips.
"""
import os
import subprocess
import sys
import cv2
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FFMPEG_BIN = os.path.join(SCRIPT_DIR, "ffmpeg", "bin")  # project-local ffmpeg folder
CROPPED_DIR = os.path.join(SCRIPT_DIR, "cropped_clips")
TRIMMED_DIR = os.path.join(SCRIPT_DIR, "trimmed_clips")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "compiled_clips")
BOOM_PATH = os.path.join(SCRIPT_DIR, "boom.mp3")
OUT_W, OUT_H = 1080, 1920  # 9:16 portrait

_ffmpeg_path = None
_ffprobe_path = None


def _find_ffmpeg():
    """Return (ffmpeg_exe, ffprobe_exe); try project ffmpeg/bin, then PATH, then Windows locations."""
    global _ffmpeg_path, _ffprobe_path
    if _ffmpeg_path is not None:
        return _ffmpeg_path, _ffprobe_path
    # 1. Project folder: ffmpeg/bin/ in this directory
    local_ffmpeg = os.path.join(FFMPEG_BIN, "ffmpeg.exe")
    local_ffprobe = os.path.join(FFMPEG_BIN, "ffprobe.exe")
    if os.path.isfile(local_ffmpeg):
        _ffmpeg_path = local_ffmpeg
        _ffprobe_path = local_ffprobe if os.path.isfile(local_ffprobe) else "ffprobe"
        return _ffmpeg_path, _ffprobe_path
    # 2. PATH
    for name in ("ffmpeg", "ffmpeg.exe"):
        try:
            subprocess.run([name, "-version"], capture_output=True, timeout=2)
            _ffmpeg_path = name
            break
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
    if _ffmpeg_path is None and sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if not base:
                continue
            for sub in ("ffmpeg\\bin\\ffmpeg.exe", "ffmpeg\\ffmpeg.exe"):
                exe = os.path.join(base, sub)
                if os.path.isfile(exe):
                    _ffmpeg_path = exe
                    break
            if _ffmpeg_path:
                break
        if _ffmpeg_path and not os.path.isfile(_ffmpeg_path):
            _ffmpeg_path = None
    for name in ("ffprobe", "ffprobe.exe"):
        try:
            subprocess.run([name, "-version"], capture_output=True, timeout=2)
            _ffprobe_path = name
            break
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
    if _ffprobe_path is None and _ffmpeg_path and sys.platform == "win32":
        probe = _ffmpeg_path.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe")
        if os.path.isfile(probe):
            _ffprobe_path = probe
    if _ffmpeg_path is None:
        _ffmpeg_path = "ffmpeg"
    if _ffprobe_path is None:
        _ffprobe_path = "ffprobe"
    return _ffmpeg_path, _ffprobe_path


def _get_audio_duration_sec(path):
    """Return duration in seconds via ffprobe, or 0 if missing/error."""
    _, ffprobe = _find_ffmpeg()
    try:
        out = subprocess.run(
            [
                ffprobe, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", path
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if out.returncode == 0 and out.stdout.strip():
            return float(out.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        pass
    return 0.0


def _has_audio(path):
    """Return True if path has an audio stream."""
    _, ffprobe = _find_ffmpeg()
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return r.returncode == 0 and r.stdout.strip() == "audio"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _trimmed_path_for_cropped(cropped_path):
    """Return path to trimmed clip that produced this cropped clip, or None."""
    base = os.path.basename(cropped_path)
    stem, ext = os.path.splitext(base)
    if not stem.endswith("_cropped"):
        return None
    trimmed_name = stem[: -len("_cropped")] + ext
    path = os.path.join(TRIMMED_DIR, trimmed_name)
    return path if os.path.isfile(path) else None


def _clear():
    os.system("cls" if sys.platform == "win32" else "clear")


def _list_videos():
    if not os.path.isdir(TRIMMED_DIR):
        return []
    return sorted(
        [f for f in os.listdir(TRIMMED_DIR) if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv"))]
    )


def _draw(videos, selected):
    _clear()
    print("Select clips (number to toggle, Enter to compile):\n")
    for i, name in enumerate(videos, 1):
        tick = " [x]" if selected[i - 1] else " [ ]"
        print(f"  {i}.{tick} {name}")
    print()


def main():
    resp = input("Do you want to compile clips? (y/n) ").strip().lower()
    if resp != "y":
        return

    videos = _list_videos()
    if not videos:
        print("No videos in trimmed_clips/.")
        return

    selected = [False] * len(videos)
    _draw(videos, selected)

    while True:
        inp = input("Number to toggle (Enter to compile): ").strip()
        if inp == "":
            break
        try:
            idx = int(inp)
            if 1 <= idx <= len(videos):
                selected[idx - 1] = not selected[idx - 1]
        except ValueError:
            pass
        _draw(videos, selected)

    to_compile = [os.path.join(TRIMMED_DIR, videos[i]) for i in range(len(videos)) if selected[i]]
    if not to_compile:
        print("No clips selected.")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, "compiled.mp4")
    out_video_only = os.path.join(OUTPUT_DIR, "compiled_video_only.mp4")

    out_fps = 30  # Fixed output fps so all clips have consistent timing

    boom_dur = _get_audio_duration_sec(BOOM_PATH) if os.path.isfile(BOOM_PATH) else 1.0
    black_frames = int(round(boom_dur * out_fps))
    if black_frames < 1:
        black_frames = 1
    black_frame = np.zeros((OUT_H, OUT_W, 3), dtype=np.uint8)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(out_video_only, fourcc, out_fps, (OUT_W, OUT_H))

    def frame_to_1080x1920(frame):
        h, w = frame.shape[:2]
        scale = min(OUT_W / w, OUT_H / h)
        nw, nh = int(w * scale), int(h * scale)
        resized = cv2.resize(frame, (nw, nh))
        out_frame = np.zeros((OUT_H, OUT_W, 3), dtype=np.uint8)
        out_frame[:] = 0
        y0 = (OUT_H - nh) // 2
        x0 = (OUT_W - nw) // 2
        out_frame[y0 : y0 + nh, x0 : x0 + nw] = resized
        return out_frame

    clip_durations_sec = []
    for i, path in enumerate(to_compile):
        cap = cv2.VideoCapture(path)
        clip_fps = cap.get(cv2.CAP_PROP_FPS) or out_fps
        frames = []
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()
        n = len(frames)
        if n == 0:
            clip_durations_sec.append(0.0)
            for _ in range(black_frames):
                out.write(black_frame)
            continue
        # Actual duration of this clip (for audio sync)
        duration_sec = n / clip_fps
        clip_durations_sec.append(duration_sec)
        # Resample to output fps: write n_out frames so duration stays correct
        n_out = max(1, int(round(n * out_fps / clip_fps)))
        for j in range(n_out):
            idx = min(int(j * clip_fps / out_fps), n - 1)
            out.write(frame_to_1080x1920(frames[idx]))
        for _ in range(black_frames):
            out.write(black_frame)

    out.release()

    # Mux video + audio: use trimmed clip audio when available, else silence; boom between
    if not clip_durations_sec:
        os.replace(out_video_only, out_path)
        print(f"Written: {out_path}")
        return

    n_clips = len(to_compile)
    video_input_idx = 2 * n_clips  # n_clips audio + n_clips boom + video

    # Audio: use same file as video when it has audio (trimmed clips), else silence
    audio_sources = [path if _has_audio(path) else None for path in to_compile]

    ffmpeg_exe, _ = _find_ffmpeg()
    cmd_inputs = [ffmpeg_exe, "-y"]
    for i in range(n_clips):
        if audio_sources[i]:
            cmd_inputs.extend(["-i", audio_sources[i]])
        else:
            cmd_inputs.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
    for _ in range(n_clips):
        cmd_inputs.extend(["-i", BOOM_PATH])
    cmd_inputs.extend(["-i", out_video_only])

    # Trim each clip audio and each boom, then concat: a0,b0,a1,b1,...,aN,bN (boom after last clip too)
    filter_parts = []
    for i in range(n_clips):
        d = clip_durations_sec[i]
        filter_parts.append(f"[{i}:a]atrim=duration={d},asetpts=PTS-STARTPTS[a{i}]")
    for k in range(n_clips):
        filter_parts.append(f"[{n_clips + k}:a]atrim=0:{boom_dur},asetpts=PTS-STARTPTS[b{k}]")
    concat_in = "".join(f"[a{k}][b{k}]" for k in range(n_clips))
    n_concat = 2 * n_clips
    filter_parts.append(concat_in + f"concat=n={n_concat}:v=0:a=1[audio]")
    filter_complex = ";".join(filter_parts)

    cmd = cmd_inputs + [
        "-filter_complex", filter_complex,
        "-map", f"{video_input_idx}:v",
        "-map", "[audio]",
        "-c:v", "libx264",
        "-c:a", "aac",
        out_path,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            raise subprocess.CalledProcessError(r.returncode, cmd, r.stdout, r.stderr)
        try:
            os.remove(out_video_only)
        except OSError:
            pass
        print(f"Written: {out_path}")
    except FileNotFoundError:
        print("ffmpeg not found. Install from https://ffmpeg.org and add it to PATH, or install to Program Files\\ffmpeg\\bin.")
        print("Saving video-only:", out_video_only)
        if os.path.isfile(out_video_only):
            os.replace(out_video_only, out_path)
    except subprocess.CalledProcessError as e:
        print("ffmpeg error:", e.stderr or e.stdout or str(e))
        print("Saving video-only:", out_video_only)
        if os.path.isfile(out_video_only):
            os.replace(out_video_only, out_path)
    except subprocess.TimeoutExpired:
        print("ffmpeg timed out. Saving video-only:", out_video_only)
        if os.path.isfile(out_video_only):
            os.replace(out_video_only, out_path)
