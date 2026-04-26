import time
import os
import sys

def cleanup(file_path, delay=180):
    """
    Wait for the specified delay and then remove the file.
    Since video files are larger than images, a longer delay (default 180s) 
    is used to ensure the Gateway has sufficient time to upload to Telegram.
    """
    try:
        print(f"[Disk Hygiene] Video cleanup process started. Waiting {delay}s before removing: {file_path}")
        time.sleep(delay)
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"[Disk Hygiene] Successfully removed video: {file_path}")
        else:
            print(f"[Disk Hygiene] Video file already gone: {file_path}")
    except Exception as e:
        print(f"[Disk Hygiene] Error during video cleanup: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Error: No file path provided for cleanup.")
        sys.exit(1)
    
    path = sys.argv[1]
    # Default delay is 180s for videos, can be overridden by 2nd argument
    delay_val = int(sys.argv[2]) if len(sys.argv) > 2 else 180
    cleanup(path, delay_val)
