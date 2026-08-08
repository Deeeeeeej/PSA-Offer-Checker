import csv
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

TARGET_ITEMS = ['151430373', '151430371', '151430372']
# Optional app launch settings. Leave blank if you will open the app manually.
APP_PACKAGE = ""
APP_ACTIVITY = ""

# Tap coordinates for the first screen.
# The confirmed magnifying-glass target for this device is the coordinate below.
MAGNIFY_GLASS_TAP_X = 780
MAGNIFY_GLASS_TAP_Y = 1980
MAGNIFY_GLASS_TAP_RADIUS = 0

# Tap coordinates for the "Search by Card or Cert" field.
# This confirmed coordinate sits lower on the screen and works for this device.
SEARCH_FIELD_TAP_X = 500
SEARCH_FIELD_TAP_Y = 2160
SEARCH_FIELD_TAP_RADIUS = 0

# Optional tap coordinates for the first result in the search list.
# The visible result row is in the upper-middle area of the screen.
FIRST_RESULT_TAP_X = 420
FIRST_RESULT_TAP_Y = 580
FIRST_RESULT_TAP_RADIUS = 120

SCREENSHOT_DIR = "screenshots"
LOG_FILE = "tap_log.txt"
OUTPUT_CSV = "offers.csv"
PRE_TAP_WAIT_SECONDS = 2
RESULT_WAIT_SECONDS = 5
POST_SELECTION_WAIT_SECONDS = 10
BACK_WAIT_SECONDS = 1


def run_command(command, check=True, text=True):
    print(f"> {' '.join(command)}")
    result = subprocess.run(command, capture_output=True, text=text)
    if check and result.returncode != 0:
        stderr = ""
        if text:
            stderr = result.stderr.strip() or result.stdout.strip() or "Unknown error"
        else:
            stderr = result.stderr.decode("utf-8", errors="ignore").strip() or "Unknown error"
        raise RuntimeError(stderr)
    return result


def ensure_device_connected():
    print("Checking ADB connection...")
    result = run_command(["adb", "devices"], check=False)
    if result.returncode != 0:
        raise RuntimeError("ADB command failed. Make sure ADB is installed and available on PATH.")

    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(lines) < 2 or "device" not in lines[1]:
        raise RuntimeError("No Android device detected. Connect a device and authorize USB debugging.")

    print("Device connected successfully.")


def ensure_screenshot_dir():
    if not os.path.exists(SCREENSHOT_DIR):
        os.makedirs(SCREENSHOT_DIR)
        print(f"Created screenshots folder: {SCREENSHOT_DIR}")


def print_image_dimensions(image_path):
    try:
        with Image.open(image_path) as img:
            print(f"Screenshot size: {img.size[0]}x{img.size[1]}")
    except Exception as exc:
        print(f"Could not read image size: {exc}")


def log_event(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def launch_app():
    if APP_PACKAGE and APP_ACTIVITY:
        print(f"Launching app: {APP_PACKAGE}/{APP_ACTIVITY}")
        run_command(["adb", "shell", "am", "start", "-n", f"{APP_PACKAGE}/{APP_ACTIVITY}"])
        time.sleep(2)
    else:
        print("No app package/activity configured. Open the target app manually on the phone.")


def dump_ui_hierarchy(output_path="window_dump.xml"):
    result = run_command(["adb", "shell", "uiautomator", "dump", f"/sdcard/{output_path}"], check=False)
    if result.returncode != 0:
        raise RuntimeError("Could not dump UI hierarchy")
    run_command(["adb", "pull", f"/sdcard/{output_path}", "."], check=False)
    return os.path.join(os.getcwd(), output_path)


def find_ui_bounds(keyword):
    path = dump_ui_hierarchy()
    try:
        import xml.etree.ElementTree as ET
        root = ET.parse(path).getroot()
    except Exception:
        return None

    def walk(node):
        attrs = node.attrib
        text = attrs.get("text", "")
        content = attrs.get("content-desc", "")
        rid = attrs.get("resource-id", "")
        cls = attrs.get("class", "")
        combo = f"{text} {content} {rid} {cls}".lower()
        if keyword.lower() in combo:
            bounds = attrs.get("bounds")
            if bounds:
                return bounds
        for child in node:
            found = walk(child)
            if found:
                return found
        return None

    return walk(root)


def tap_center_of_bounds(bounds):
    if not bounds:
        return None
    match = re.search(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
    if not match:
        return None
    x1, y1, x2, y2 = map(int, match.groups())
    x = (x1 + x2) // 2
    y = (y1 + y2) // 2
    return x, y


def log_tap_attempt(step_name, tap_x, tap_y):
    log_event(f"{step_name} candidate tap at ({tap_x}, {tap_y})")


def tap_magnifying_glass():
    x = MAGNIFY_GLASS_TAP_X
    y = MAGNIFY_GLASS_TAP_Y
    print(f"Waiting {PRE_TAP_WAIT_SECONDS} seconds before tapping target...")
    time.sleep(PRE_TAP_WAIT_SECONDS)
    log_event(f"Tap target point at ({x}, {y})")

    run_command(["adb", "shell", "input", "tap", str(x), str(y)], check=False)
    log_tap_attempt("magnifying glass", x, y)
    time.sleep(0.2)
    time.sleep(0.5)


def tap_search_field():
    x = SEARCH_FIELD_TAP_X
    y = SEARCH_FIELD_TAP_Y
    print(f"Waiting {PRE_TAP_WAIT_SECONDS} seconds before tapping search field target...")
    time.sleep(PRE_TAP_WAIT_SECONDS)
    log_event(f"Tap search field target at ({x}, {y})")

    run_command(["adb", "shell", "input", "tap", str(x), str(y)], check=False)
    log_tap_attempt("search field", x, y)
    time.sleep(0.2)
    time.sleep(0.5)


def tap_first_search_result():
    x = FIRST_RESULT_TAP_X
    y = FIRST_RESULT_TAP_Y
    radius = FIRST_RESULT_TAP_RADIUS
    print(f"Waiting {PRE_TAP_WAIT_SECONDS} seconds before tapping first result target...")
    time.sleep(PRE_TAP_WAIT_SECONDS)
    log_event(f"Tap first result target region centered at ({x}, {y}) with radius {radius}")

    first_tap_x = x
    first_tap_y = y
    run_command(["adb", "shell", "input", "tap", str(first_tap_x), str(first_tap_y)], check=False)
    log_tap_attempt("first search result", first_tap_x, first_tap_y)
    time.sleep(0.2)
    time.sleep(0.5)


def capture_current_screen(index=1):
    screenshot_path = os.path.join(SCREENSHOT_DIR, f"result_{index}.png")
    print(f"Capturing current screen to {screenshot_path}...")
    screenshot_result = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True)
    if screenshot_result.returncode != 0:
        raise RuntimeError(screenshot_result.stderr.decode("utf-8", errors="ignore").strip() or "Failed to capture screenshot")

    with open(screenshot_path, "wb") as handle:
        handle.write(screenshot_result.stdout)

    print_image_dimensions(screenshot_path)
    print(f"Saved screenshot: {screenshot_path}")


def parse_offer_text(text):
    values = {}
    
    # 1. Name
    name_match = re.search(r'((?:19|20)\d{2}\s+POKEMON[\s\S]*?)(?=\n\$|\nItem Grade)', text)
    values["name"] = re.sub(r'\s+', ' ', name_match.group(1)).strip() if name_match else "N/A"
        
    # 2. Offer
    offer_match = re.search(r'\$(\d+[\d,]*\.\d+)\s*Offer', text, re.IGNORECASE)
    values["active_offer"] = f"${offer_match.group(1)}" if offer_match else ""
    
    # 3. Grade & Estimate
    grade_est_match = re.search(r'Item Grade PSA Estimate[^\n]*\n(.*?)\s+(\$\d+[\d,]*\.\d+|-|[\d,]+\.\d+)', text)
    if grade_est_match:
        values["item_grade"] = grade_est_match.group(1).strip()
        values["psa_estimate"] = grade_est_match.group(2).strip()
    else:
        grade_match = re.search(r'Item Grade\s+(GEM MT 10|MINT 9|NM-MT 8|EX \d|PR \d|FR \d|GOOD \d|VG \d|VG-EX \d|EX-MT \d)', text)
        values["item_grade"] = grade_match.group(1) if grade_match else "N/A"
        values["psa_estimate"] = "N/A"
        
    # 4. POP & POP Higher
    pop_match = re.search(r'Population Pop Higher\n([A\d,\.]+)\s*\(?([fe\d,\.]+|O)\)?', text)
    if pop_match:
        pop = pop_match.group(1).strip()
        pop_higher = pop_match.group(2).strip()
        # Correct common OCR mistakes
        if pop == 'A': 
            pop = '4' 
        if pop_higher in ['fe', 'O']: 
            pop_higher = '0' 
        values["pop"] = pop
        values["pop_higher"] = pop_higher
    else:
        values["pop"] = "N/A"
        values["pop_higher"] = "N/A"

    # Evaluate has_active_offer using the raw text
    values["has_active_offer"] = bool(values["active_offer"]) and "no active offers" not in text.lower()
    
    return values


def ocr_image(image_path):
    try:
        import pytesseract
    except ImportError as exc:
        raise RuntimeError("pytesseract is required for OCR. Install it with `pip install pytesseract` and ensure Tesseract is installed.") from exc

    tesseract_binary = shutil.which("tesseract")
    if not tesseract_binary:
        raise RuntimeError("Tesseract is not installed or not on PATH. Install Tesseract OCR and ensure the `tesseract` executable is available.")

    pytesseract.pytesseract.tesseract_cmd = tesseract_binary

    with Image.open(image_path) as img:
        text = pytesseract.image_to_string(img)
    return text


def append_offer_row(item, index, image_path):
    text = ocr_image(image_path)
    offer_data = parse_offer_text(text)
    offer_data.update({
        "card_id": item,
        "image_path": image_path,
        "processed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })

    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "card_id",
            "image_path",
            "processed_at",
            "item_grade",
            "name",
            "pop",
            "pop_higher",
            "psa_estimate",
            "active_offer",
            "has_active_offer",
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow(offer_data)

    print(f"Wrote OCR row for card {item} to {OUTPUT_CSV}")


def process_item(item, index):
    print(f"\n[{index}] Processing: {item}")

    launch_app()
    tap_magnifying_glass()
    tap_search_field()

    print("Typing item into the active field...")
    run_command(["adb", "shell", "input", "text", item])

    print("Pressing Enter...")
    run_command(["adb", "shell", "input", "keyevent", "66"])

    print(f"Waiting {RESULT_WAIT_SECONDS} seconds for the app to load results...")
    time.sleep(RESULT_WAIT_SECONDS)

    tap_first_search_result()

    print(f"Waiting {POST_SELECTION_WAIT_SECONDS} seconds before taking the screenshot...")
    time.sleep(POST_SELECTION_WAIT_SECONDS)

    screenshot_path = os.path.join(SCREENSHOT_DIR, f"result_{index}.png")
    print(f"Capturing screenshot to {screenshot_path}...")
    screenshot_result = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True)
    if screenshot_result.returncode != 0:
        raise RuntimeError(screenshot_result.stderr.decode("utf-8", errors="ignore").strip() or "Failed to capture screenshot")

    with open(screenshot_path, "wb") as handle:
        handle.write(screenshot_result.stdout)

    print_image_dimensions(screenshot_path)
    append_offer_row(item, index, screenshot_path)

    print("Sending Back button...")
    run_command(["adb", "shell", "input", "keyevent", "4"])
    print("Sending Back button...")
    run_command(["adb", "shell", "input", "keyevent", "4"])

    time.sleep(BACK_WAIT_SECONDS)
    print(f"Completed item {index}.")


def main():
    print("Starting mobile workflow automation...")
    ensure_screenshot_dir()
    ensure_device_connected()

    print(f"Target items: {TARGET_ITEMS}")
    for index, item in enumerate(TARGET_ITEMS, start=1):
        try:
            process_item(str(item), index)
        except Exception as exc:
            print(f"ERROR: {exc}")
            break

    print("\nAutomation finished.")


if __name__ == "__main__":
    main()
