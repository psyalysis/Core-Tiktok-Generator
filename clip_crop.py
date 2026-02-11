"""
Crop a video from trimmed_clips/ to 9:16 (or 3:4 if 9:16 would cut too much).
Uses per-frame person detection with smoothed center so the person stays centered.
"""
import os
import cv2
import numpy as np

TRIMMED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trimmed_clips")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cropped_clips")
MIN_RATIO_9_16 = 0.5  # Use 9:16 only if crop keeps at least this fraction of frame area
SMOOTH_ALPHA = 0.035   # Lower = smoother tracking (0.1–0.3 typical)


def list_videos():
    if not os.path.isdir(TRIMMED_DIR):
        return []
    return [f for f in os.listdir(TRIMMED_DIR) if f.lower().endswith((".mp4", ".avi", ".mov", ".mkv"))]


def select_video():
    videos = sorted(list_videos())
    if not videos:
        print("No videos in trimmed_clips/")
        return None
    print("Videos in trimmed_clips/:")
    for i, name in enumerate(videos, 1):
        print(f"  {i}. {name}")
    while True:
        try:
            choice = input("Enter number: ").strip()
            idx = int(choice)
            if 1 <= idx <= len(videos):
                return os.path.join(TRIMMED_DIR, videos[idx - 1])
        except (ValueError, KeyboardInterrupt):
            pass
        print("Invalid. Try again.")


def choose_aspect(w, h):
    """Return (crop_w, crop_h) for 9:16 or 3:4; use 3:4 if 9:16 would cut too much."""
    # 9:16 portrait: fit largest 9:16 inside (w, h)
    crop_w_916 = min(w, int(h * 9 / 16))
    crop_h_916 = int(crop_w_916 * 16 / 9)
    area_916 = crop_w_916 * crop_h_916
    total = w * h
    if total <= 0:
        return (w, h)
    if area_916 / total >= MIN_RATIO_9_16:
        return (crop_w_916, crop_h_916)
    # 3:4 portrait
    crop_w_34 = min(w, int(h * 3 / 4))
    crop_h_34 = int(crop_w_34 * 4 / 3)
    return (crop_w_34, crop_h_34)


def detect_person_center(frame, hog):
    """Return (cx, cy) of largest person bbox, or frame center if none."""
    h, w = frame.shape[:2]
    center_fallback = (w / 2, h / 2)
    # HOG works better on smaller scale
    scale = 400 / max(w, h) if max(w, h) > 400 else 1.0
    small = cv2.resize(frame, None, fx=scale, fy=scale) if scale != 1.0 else frame
    rects, _ = hog.detectMultiScale(small, winStride=(8, 8), padding=(16, 16), scale=1.05)
    if len(rects) == 0:
        return center_fallback
    # Largest bbox by area, then center in original coords
    rects = (rects / scale).astype(int) if scale != 1.0 else rects
    x, y, rw, rh = max(rects, key=lambda r: r[2] * r[3])
    cx = x + rw / 2
    cy = y + rh / 2
    return (cx, cy)


def clamp_center(cx, cy, crop_w, crop_h, frame_w, frame_h):
    """Clamp (cx, cy) so crop rect stays inside frame."""
    half_w = crop_w / 2
    half_h = crop_h / 2
    cx = max(half_w, min(frame_w - half_w, cx))
    cy = max(half_h, min(frame_h - half_h, cy))
    return (cx, cy)


def run_cropper(path):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        print("Could not open video.")
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    crop_w, crop_h = choose_aspect(w, h)
    print(f"Aspect: {crop_w}x{crop_h} (9:16 used if kept >= {MIN_RATIO_9_16*100:.0f}% of area)")

    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    base, ext = os.path.splitext(os.path.basename(path))
    out_name = f"{base}_cropped{ext}"
    out_path = os.path.join(OUTPUT_DIR, out_name)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(out_path, fourcc, fps, (crop_w, crop_h))

    smooth_cx, smooth_cy = w / 2, h / 2
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        det_cx, det_cy = detect_person_center(frame, hog)
        smooth_cx = SMOOTH_ALPHA * det_cx + (1 - SMOOTH_ALPHA) * smooth_cx
        smooth_cy = SMOOTH_ALPHA * det_cy + (1 - SMOOTH_ALPHA) * smooth_cy
        cx, cy = clamp_center(smooth_cx, smooth_cy, crop_w, crop_h, w, h)
        x1 = int(cx - crop_w / 2)
        y1 = int(cy - crop_h / 2)
        x1 = max(0, min(w - crop_w, x1))
        y1 = max(0, min(h - crop_h, y1))
        crop = frame[y1 : y1 + crop_h, x1 : x1 + crop_w]
        if crop.shape[0] == crop_h and crop.shape[1] == crop_w:
            out.write(crop)
        frame_idx += 1
        if frame_idx % 30 == 0:
            print(f"  Frame {frame_idx}/{total}")

    cap.release()
    out.release()
    print(f"Written: {out_path}")
    return out_path


def main():
    last_output = None
    while True:
        video_path = select_video()
        if not video_path:
            break
        last_output = run_cropper(video_path)
        while True:
            resp = input("Crop another clip? (y/n) ").strip().lower()
            if resp in ("y", "n"):
                break
            print("Invalid. Enter y or n.")
        if resp != "y":
            break
    return last_output
