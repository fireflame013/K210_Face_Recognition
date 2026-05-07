import urllib.request
import json

# Try to find working download links
urls_to_try = [
    # Official Sipeed
    ("https://dl.sipeed.com/shareURL/MAIX/MaixPy/model/yolo_face_detect/yolo_face_detect.kmodel", "yolo_face_detect.kmodel"),
    # Alternative Sipeed
    ("https://dl.sipeed.com/file/MAIX/MaixPy/model/yolo_face_detect/yolo_face_detect.kmodel", "yolo2.kmodel"),
    # Try without shareURL
    ("https://dl.sipeed.com/MAIX/MaixPy/model/yolo_face_detect/yolo_face_detect.kmodel", "yolo3.kmodel"),
]

for url, name in urls_to_try:
    try:
        print(f"Trying: {url}")
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        resp = urllib.request.urlopen(req, timeout=10)
        content = resp.read()
        ct = resp.headers.get('Content-Type', '')
        print(f"  Status: {resp.status}, Content-Type: {ct}, Size: {len(content)}")
        if b'<html' not in content[:100].lower() and len(content) > 1000:
            print(f"  ✅ Looks like a real file!")
            with open(f"/mnt/KPU/{name}", 'wb') as f:
                f.write(content)
            print(f"  Saved as /mnt/KPU/{name}")
        else:
            print(f"  ❌ HTML or too small")
    except Exception as e:
        print(f"  ❌ Error: {e}")
