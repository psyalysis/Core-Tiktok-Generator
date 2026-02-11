import clip_scrape
import clip_trim
import clip_compile

import cv2


def main():
    print("_" * 25, "Scraping clips", "_" * 25)
    clip_scrape.main()
    print("_" * 25, "Trimming clips (auto-crops after each save)", "_" * 25)
    print("[S = Save | Q = Quit | Left/Right = -/+ playback | I = Start | O = End]")
    clip_trim.main()
    print("*" * 25, "Clips processed successfully", "*" * 25)
    clip_compile.main()

    """if output:
        cap = cv2.VideoCapture(output)
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 25
            delay_ms = max(1, int(1000 / fps))
            while True:
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                cv2.imshow("Video", frame)
                if cv2.waitKey(delay_ms) & 0xFF == ord('q'):
                    break
            cap.release()
        cv2.destroyAllWindows()"""
    
if __name__ == "__main__":
    main()