import qrcode
import os

def generate_qr(session_id):

    BASE_URL = "https://stapedial-glenn-lacrimal.ngrok-free.dev"  # paste your ngrok link

    url = f"{BASE_URL}/attendance/{session_id}"

    folder = "app/static/qr_codes"

    if not os.path.exists(folder):
        os.makedirs(folder)

    file_path = f"{folder}/{session_id}.png"

    img = qrcode.make(url)
    img.save(file_path)

    # VERY IMPORTANT: return correct URL path
    return f"qr_codes/{session_id}.png"