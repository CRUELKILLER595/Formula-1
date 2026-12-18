from pathlib import Path
from datetime import datetime
import re
import shutil

ROOT = Path(__file__).resolve().parents[2]

TARGET = ROOT / "frontend/src/components/DriverStoredGallery.jsx"

text = TARGET.read_text(encoding="utf-8")

pattern = re.compile(
    r'function getDisplayTitle\(image, driverName\)\s*\{.*?\n\}',
    re.DOTALL
)

replacement = """function getDisplayTitle(image, driverName) {
    const rawTitle =
        image.commonsTitle ||
        image.caption ||
        `${driverName} · ${image.role || 'Gallery image'}`;

    return String(rawTitle)
        .replace(/^File:/i, '')
        .replace(/_/g, ' ')
        .replace(/\\.(?:jpe?g|png|webp|gif|avif)$/i, '')
        .trim();
}"""

matches = list(pattern.finditer(text))

if len(matches) != 1:
    raise SystemExit(
        f"Expected one getDisplayTitle function, found {len(matches)}. "
        "No changes made."
    )

backup = TARGET.with_name(
    TARGET.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S")
)

shutil.copy2(TARGET, backup)

text = pattern.sub(replacement, text, count=1)
TARGET.write_text(text, encoding="utf-8")

print("Gallery caption extension cleanup applied.")
print(f"Backup: {backup}")