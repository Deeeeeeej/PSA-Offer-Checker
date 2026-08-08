import importlib.util
import csv
import re
from pathlib import Path

import pytest

module_path = Path(__file__).resolve().parents[1] / "auto.py"
spec = importlib.util.spec_from_file_location("auto", module_path)
auto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auto)


def test_all_screenshots_yield_parsed_csv():
    base_dir = Path(__file__).resolve().parents[1]
    screenshots_dir = base_dir / "screenshots"
    test_dir = Path(__file__).resolve().parent

    if not screenshots_dir.exists():
        pytest.skip(f"Missing screenshots directory: {screenshots_dir}")

    # Grab all PNG and JPG files in the directory
    image_paths = list(screenshots_dir.glob("*.png")) + list(screenshots_dir.glob("*.jpg"))
    if not image_paths:
        pytest.skip(f"No images found in: {screenshots_dir}")

    csv_file_path = test_dir / "ocr_manual_verification.csv"
    csv_data = []
    failures = []

    for image_path in image_paths:
        try:
            text = auto.ocr_image(str(image_path))
            print(f"OCR output for {image_path.name}:\n{text}\n{'-'*40}")
            
            if not text.strip():
                failures.append(f"OCR returned empty text for {image_path.name}")
                continue

            # --- Parsing Logic ---
            
            # 1. Name
            name_match = re.search(r'((?:19|20)\d{2}\s+POKEMON[\s\S]*?)(?=\n\$|\nItem Grade)', text)
            name = re.sub(r'\s+', ' ', name_match.group(1)).strip() if name_match else "N/A"
                
            # 2. Offer
            offer_match = re.search(r'\$(\d+[\d,]*\.\d+)\s*Offer', text, re.IGNORECASE)
            offer = f"${offer_match.group(1)}" if offer_match else "N/A"
            
            # 3. Grade & Estimate
            grade_est_match = re.search(r'Item Grade PSA Estimate[^\n]*\n(.*?)\s+(\$\d+[\d,]*\.\d+|-|[\d,]+\.\d+)', text)
            if grade_est_match:
                grade = grade_est_match.group(1).strip()
                estimate = grade_est_match.group(2).strip()
            else:
                grade_match = re.search(r'Item Grade\s+(GEM MT 10|MINT 9|NM-MT 8|EX \d|PR \d|FR \d|GOOD \d|VG \d|VG-EX \d|EX-MT \d)', text)
                grade = grade_match.group(1) if grade_match else "N/A"
                estimate = "N/A"
                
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
            else:
                pop = "N/A"
                pop_higher = "N/A"

            # Append parsed data
            csv_data.append({
                "Image": image_path.name,
                "Name": name,
                "Item Grade": grade,
                "POP": pop,
                "POP Higher": pop_higher,
                "PSA Estimate": estimate,
                "Active Offer": offer
            })
                
        except RuntimeError as exc:
            failures.append(f"Runtime error on {image_path.name}: {exc}")

    # Create the CSV in the test directory for manual verification
    fieldnames = ["Image", "Name", "Item Grade", "POP", "POP Higher", "PSA Estimate", "Active Offer"]
    with open(csv_file_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_data)

    print(f"\nManual verification CSV created at: {csv_file_path}")

    # Assert at the end so the CSV still generates even if some images fail
    assert not failures, "OCR processing failed for some images:\n" + "\n".join(failures)