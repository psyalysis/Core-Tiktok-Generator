"""
Trim a video from scraped_clips/ by setting in (I) and out (O) points.
Left/Right = move 10 frames. I = start, O = end. S = save trimmed clip (then auto-crop). Q = quit.
Uses ffmpeg when available to keep audio; falls back to OpenCV if ffmpeg fails.
"""
import os
import subprocess
import cv2
import clip_crop
from clip_compile import _find_ffmpeg

SCRAPED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scraped_clips")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trimmed_clips")
FRAME_STEP = 10


def list_videos():
    if not os.path.isdir(SCRAPED_DIR):
        return []
    return [f for f in os.listdir(SCRAPED_DIR) if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv"))]


def select_video():
    videos = sorted(list_videos())
    if not videos:
        print("No videos in scraped_clips/")
        return None
    print("Videos in scraped_clips/:")
    for i, name in enumerate(videos, 1):
        print(f"  {i}. {name}")
    while True:
        try:
            choice = input("Enter number: ").strip()
            idx = int(choice)
            if 1 <= idx <= len(videos):
                return os.path.join(SCRAPED_DIR, videos[idx - 1])      
        except (ValueError, KeyboardInterrupt):
            pass
        print("No Video input. Skipping.")
        return None
        


def run_trimmer(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        print("Could not open video.")
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    frame_idx = 0
    in_point = None
    out_point = None
    win = "Trim - I=in O=out L/R=10 frames S=save Q=quit"

    while True:
        cap = cv2.VideoCapture(path)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, frame = cap.read()
        cap.release()
        if not ok:
            frame_idx = max(0, min(frame_idx, total - 1))
            continue

        h, w = frame.shape[:2]
        h //= 2
        w //= 2
        display = frame.copy()
        text = f"Frame {frame_idx} / {total}"
        cv2.putText(display, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        if in_point is not None:
            cv2.putText(display, f"In: {in_point}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        if out_point is not None:
            cv2.putText(display, f"Out: {out_point}", (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.imshow(win, display)
        key = cv2.waitKeyEx(1)

        if key == ord("q") or key == ord("Q"):
            break
        elif key in (2424832, 63234):  # Left (Windows, Linux)
            frame_idx = max(0, frame_idx - FRAME_STEP)
        elif key in (2555904, 63235):  # Right (Windows, Linux)
            frame_idx = min(total - 1, frame_idx + FRAME_STEP)
        elif key in (ord("i"), ord("I")):
            in_point = frame_idx
            print(f"In point: {in_point}")
        elif key in (ord("o"), ord("O")):
            out_point = frame_idx
            print(f"Out point: {out_point}")
        elif key in (ord("s"), ord("S")):
            if in_point is None or out_point is None:
                print("Set both I and O first.")
                continue
            start, end = min(in_point, out_point), max(in_point, out_point)
            trimmed_path = save_trimmed(path, start, end, fps)
            # Cropping temporarily disabled – compile uses trimmed clips
            # if trimmed_path:
            #     print("Cropping...")
            #     clip_crop.run_cropper(trimmed_path)
            print("Saved.")
            cv2.destroyAllWindows()
    cv2.destroyAllWindows()



def _next_trimmed_index(base, ext):
    """Return next available number (1, 2, ...) for base_trimmed_N so we don't overwrite."""
    if not os.path.isdir(OUTPUT_DIR):
        return 1
    used = []
    for f in os.listdir(OUTPUT_DIR):
        if not f.lower().endswith(ext.lower()):
            continue
        stem, _ = os.path.splitext(f)
        if stem == f"{base}_trimmed":
            used.append(1)
        elif stem.startswith(f"{base}_trimmed_") and stem[len(base) + 9 :].isdigit():
            used.append(int(stem[len(base) + 9 :]))
    return max(used, default=0) + 1


def _trim_with_ffmpeg(src_path, out_path, start_frame, end_frame, fps):
    """Return True if ffmpeg succeeded (keeps audio)."""
    ffmpeg_exe, _ = _find_ffmpeg()
    start_sec = start_frame / fps
    duration_sec = (end_frame - start_frame + 1) / fps
    cmd = [
        ffmpeg_exe, "-y", "-i", src_path,
        "-ss", str(start_sec), "-t", str(duration_sec),
        "-c:v", "libx264", "-c:a", "aac",
        out_path,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return r.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def save_trimmed(src_path, start_frame, end_frame, fps):
    base, ext = os.path.splitext(os.path.basename(src_path))
    n = _next_trimmed_index(base, ext)
    out_name = f"{base}_trimmed_{n}{ext}"
    out_path = os.path.join(OUTPUT_DIR, out_name)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if _trim_with_ffmpeg(src_path, out_path, start_frame, end_frame, fps):
        print(f"Written (with audio): {out_path}")
        return out_path
    # Fallback: OpenCV (no audio)
    print("ffmpeg not used or failed; saving video-only trim.")
    cap = cv2.VideoCapture(src_path)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
    for _ in range(end_frame - start_frame + 1):
        ok, frame = cap.read()
        if not ok:
            break
        out.write(frame)
    cap.release()
    out.release()
    print(f"Written: {out_path}")
    return out_path


def main():
    while True:
        video_path = select_video()
        if not video_path:
            break
        run_trimmer(video_path)
        while True:
            resp = input("Trim another clip? (y/n) ").strip().lower()
            if resp in ("y", "n"):
                break
            print("Invalid. Enter y or n.")
        if resp != "y":
            break
