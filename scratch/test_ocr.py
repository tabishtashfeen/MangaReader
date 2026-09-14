import cv2
from backend.speech_engine import speech_engine

def test():
    import numpy as np
    # We'll just test the OCR cleaning or something
    # Actually, we can run a mock OCR on a dummy text.
    from backend.ocr_cleaner import reconstruct_vertical_lines, detect_bubble_orientation
    print("Vertical orientation (w=10, h=30):", detect_bubble_orientation(0, 0, 10, 30))
    print("Vertical lines:", reconstruct_vertical_lines(["T", "H", "I", "S", " ", "I", "S", " ", "T", "E", "S", "T"]))

if __name__ == "__main__":
    test()
