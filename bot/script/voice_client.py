#!/usr/bin/env python3
"""
Simple continuous voice client - records and plays 16kHz PCM audio.
Uses only /audio (POST) and /response (GET) endpoints.
"""

import subprocess
import requests
import threading
import time
import os

SERVER = "http://10.0.0.51:8000"  # Your computer's IP on the same WiFi

def record_and_send():
    """Continuously record and send 16kHz PCM audio."""
    while True:
        try:
            # Record 2 seconds of 16kHz mono 16-bit PCM
            subprocess.run([
                "rec", "-t", "raw", "-r", "16000", "-b", "16", "-c", "1", "-e", "signed",
                "chunk.raw", "trim", "0", "2"
            ], capture_output=True)
            
            # Send to server
            if os.path.exists("chunk.raw") and os.path.getsize("chunk.raw") > 0:
                with open("chunk.raw", "rb") as f:
                    requests.post(f"{SERVER}/audio", files={"file": f}, timeout=5)
        except Exception as e:
            print(f"Record error: {e}")
            time.sleep(1)

def poll_and_play():
    """Continuously poll for 16kHz PCM responses and play them."""
    while True:
        time.sleep(0.5)
        try:
            resp = requests.get(f"{SERVER}/response", timeout=5)
            if resp.content and len(resp.content) > 100:
                with open("response.raw", "wb") as f:
                    f.write(resp.content)
                # Play 16kHz mono 16-bit PCM
                subprocess.run([
                    "play", "-t", "raw", "-r", "16000", "-b", "16", "-c", "1", "-e", "signed",
                    "response.raw"
                ], capture_output=True)
        except Exception as e:
            print(f"Poll error: {e}")
            time.sleep(2)

if __name__ == "__main__":
    print(f"Connecting to {SERVER}")
    print("Starting voice chat... Press Ctrl+C to stop")
    print("Speak into your microphone!")
    
    record_thread = threading.Thread(target=record_and_send, daemon=True)
    play_thread = threading.Thread(target=poll_and_play, daemon=True)
    
    record_thread.start()
    play_thread.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopped.")
