from pathlib import Path
from html import escape
import csv

ROOT = Path(__file__).resolve().parents[2]

IMAGE_ROOT = ROOT / "frontend/public/driver-images/legacy"
MANIFEST = ROOT / "data/driver_media_upload_manifest.csv"
OUTPUT = ROOT / "data/legacy_portrait_audit.html"

SLOTS = [
    "profile",
    "gallery-1",
    "gallery-2",
    "gallery-3",
    "gallery-4",
    "gallery-5",
]

EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def load_driver_names():
    names = {}

    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row.get("Media Scope") == "legacy":
                names[row["Driver Slug"]] = row["Driver"]

    return names


def find_image(folder, slot):
    for extension in EXTENSIONS:
        candidate = folder / f"{slot}{extension}"
        if candidate.is_file():
            return candidate
    return None


def main():
    names = load_driver_names()
    rows = []

    for folder in sorted(IMAGE_ROOT.iterdir()):
        if not folder.is_dir():
            continue

        slug = folder.name
        name = names.get(slug, slug.replace("-", " ").title())

        cards = []

        for slot in SLOTS:
            image = find_image(folder, slot)

            if image:
                relative_path = "../frontend/public/" + image.relative_to(
                    ROOT / "frontend/public"
                ).as_posix()

                cards.append(f"""
                    <article class="photo">
                        <h3>{escape(slot)}</h3>
                        <a href="{escape(relative_path)}" target="_blank">
                            <img src="{escape(relative_path)}"
                                 alt="{escape(name)} {escape(slot)}">
                        </a>
                        <p>{escape(image.name)}</p>
                    </article>
                """)
            else:
                cards.append(f"""
                    <article class="photo missing">
                        <h3>{escape(slot)}</h3>
                        <p>Missing image</p>
                    </article>
                """)

        rows.append(f"""
            <section class="driver">
                <h2>{escape(name)} <small>{escape(slug)}</small></h2>
                <div class="photos">
                    {''.join(cards)}
                </div>
            </section>
        """)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrackSide Legacy Portrait Audit</title>
<style>
body {{
    margin: 0;
    padding: 24px;
    background: #080d16;
    color: #f4f6fa;
    font-family: Arial, sans-serif;
}}
h1 {{ margin-bottom: 8px; }}
.intro {{ color: #aab4c3; margin-bottom: 28px; }}
.driver {{
    margin: 28px 0;
    padding: 18px;
    background: #111c2a;
    border: 1px solid #29374a;
    border-radius: 12px;
}}
.driver h2 {{
    margin: 0 0 16px;
}}
.driver h2 small {{
    color: #8997aa;
    font-size: 12px;
    font-weight: normal;
}}
.photos {{
    display: grid;
    grid-template-columns: repeat(6, minmax(130px, 1fr));
    gap: 12px;
}}
.photo {{
    min-width: 0;
    padding: 8px;
    background: #192638;
    border-radius: 8px;
}}
.photo h3 {{ font-size: 13px; }}
.photo img {{
    width: 100%;
    height: 145px;
    object-fit: contain;
    background: #080d16;
}}
.photo p {{
    color: #aab4c3;
    font-size: 11px;
    overflow-wrap: anywhere;
}}
.missing {{ color: #ef8585; }}
@media(max-width: 1000px) {{
    .photos {{ grid-template-columns: repeat(3, 1fr); }}
}}
@media(max-width: 550px) {{
    .photos {{ grid-template-columns: repeat(2, 1fr); }}
}}
</style>
</head>
<body>
<h1>TrackSide — Legacy Portrait Audit</h1>
<p class="intro">
Review each driver's profile and five gallery images.
Identify images that actually show the driver's face.
</p>
{''.join(rows)}
</body>
</html>
"""

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")

    print(f"Drivers inspected: {len(rows)}")
    print(f"Audit generated: {OUTPUT}")


if __name__ == "__main__":
    main()