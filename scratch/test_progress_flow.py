import urllib.request
import json
import time
import threading

def poll_progress():
    for _ in range(6):
        time.sleep(0.5)
        try:
            req = urllib.request.urlopen("http://127.0.0.1:8000/api/download/progress", timeout=5)
            data = json.loads(req.read().decode())
            print(f"[Progress Poll] Phase: {data.get('phase')}, Pages: {data.get('pages_percent')}%, TTS: {data.get('tts_percent')}%, Speaker: {data.get('tts_speaker')}")
        except Exception as e:
            print("[Progress Poll Error]", e)

t = threading.Thread(target=poll_progress)
t.start()

print("Triggering /api/chapters/The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1a/process...")
req = urllib.request.Request("http://127.0.0.1:8000/api/chapters/The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1a/process", method="POST")
resp = urllib.request.urlopen(req, timeout=60)
res_data = json.loads(resp.read().decode())
print("Process completed:", res_data.get("status"))

t.join()
print("Test completed successfully!")
