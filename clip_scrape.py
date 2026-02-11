from pathlib import Path
import yt_dlp

OUTPUT_DIR = Path("scraped_clips")
OUTPUT_DIR.mkdir(exist_ok=True)

links = []
print("Paste links one per line. Press Enter to start downloading.\n")

def main():
    while True:
        line = input("Link: ").strip()
        if not line:
            break
        name = input("Name: ").strip()
        if not name:
            continue
        name = name.replace(" ", "_")
        name = name.replace(":", "_")
        name = name.replace("?", "_")
        name = name.replace("*", "_")
        name = name.replace("|", "_")
        name = name.replace("<", "_")
        name = name.replace(">", "_")
        name = name.replace("\"", "_")
        name = name.replace("/", "_")
        name = name.replace("\\", "_")
        links.append([line, name])
    
    if not links:
        print("No links entered. Skipping.")
        return
    
    print(f"\nDownloading {len(links)} video(s)...\n")

    for i, (url, name) in enumerate(links, 1):
        print(f"[{i}/{len(links)}] {name} — {url}")
        opts = {
            "outtmpl": str(OUTPUT_DIR / f"{name}.%(ext)s"),
            "quiet": False,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])

    print(f"\nDone. Files in {OUTPUT_DIR}/")
