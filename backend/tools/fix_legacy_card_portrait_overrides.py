from pathlib import Path
from datetime import datetime
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "frontend/src/components/DriverDirectoryCard.jsx"

OVERRIDE_BLOCK = '''\n\n// Use the clearest existing gallery portraits for these three legacy directory cards.\n// This affects directory cards only; the profile page and Firestore records remain unchanged.\nconst LEGACY_CARD_PORTRAIT_OVERRIDES = {\n    "james-hunt": "gallery-5",\n    "niki-lauda": "gallery-4",\n    "nigel-mansell": "gallery-5",\n};\n\nfunction getLegacyCardPortrait(media, slug, overrideFailed = false) {\n    const overrideRole = LEGACY_CARD_PORTRAIT_OVERRIDES[slug];\n\n    if (overrideRole) {\n        if (overrideFailed) return null;\n        const order = Number(overrideRole.split("-")[1]);\n        return (media?.galleryImages || []).find(\n            (image) => image?.role === overrideRole || Number(image?.order) === order\n        ) || null;\n    }\n\n    return media?.profileImage || null;\n}\n'''


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label} anchor; found {count}. No file written.")
    return text.replace(old, new, 1)


def main() -> int:
    if not TARGET.is_file():
        print(f"ERROR: Could not find {TARGET}")
        return 1

    text = TARGET.read_text(encoding="utf-8")

    if "LEGACY_CARD_PORTRAIT_OVERRIDES" in text:
        print("Portrait override patch already appears to be installed. No changes made.")
        return 0

    original = text

    text = replace_once(
        text,
        "import './DriverDirectoryCard.css';",
        "import './DriverDirectoryCard.css';" + OVERRIDE_BLOCK,
        "CSS import",
    )

    text = replace_once(
        text,
        "    const [fallbackFailed, setFallbackFailed] = useState(false);",
        "    const [fallbackFailed, setFallbackFailed] = useState(false);\n"
        "    const [legacyOverrideFailed, setLegacyOverrideFailed] = useState(false);",
        "fallback image state",
    )

    text = replace_once(
        text,
        """        if (!shouldLoad || !legacy || !mediaSlug) return undefined;\n\n        getDriverMedia('legacy', mediaSlug)""",
        """        if (!shouldLoad || !legacy || !mediaSlug) return undefined;\n\n        setLegacyOverrideFailed(false);\n        getDriverMedia('legacy', mediaSlug)""",
        "legacy media effect",
    )

    old_search_effect = """    useEffect(() => {
        let cancelled = false;
        if (!shouldLoad || !legacy || !imageQuery || storedMedia?.profileImage?.url) return undefined;

        searchCommonsImages(imageQuery, 1)
            .then((images) => { if (!cancelled) setCommonsImage(images[0] || null); })
            .catch(() => { if (!cancelled) setCommonsImage(null); });

        return () => { cancelled = true; };
    }, [legacy, shouldLoad, imageQuery, storedMedia]);"""

    new_search_effect = """    useEffect(() => {
        let cancelled = false;
        const storedCardPortrait = getLegacyCardPortrait(storedMedia, mediaSlug, legacyOverrideFailed);
        if (!shouldLoad || !legacy || !imageQuery || storedCardPortrait?.url) return undefined;

        searchCommonsImages(imageQuery, 1)
            .then((images) => { if (!cancelled) setCommonsImage(images[0] || null); })
            .catch(() => { if (!cancelled) setCommonsImage(null); });

        return () => { cancelled = true; };
    }, [legacy, shouldLoad, imageQuery, storedMedia, mediaSlug, legacyOverrideFailed]);"""

    text = replace_once(text, old_search_effect, new_search_effect, "Commons fallback effect")

    old_image_block = """    const image = legacy
        ? (storedMedia?.profileImage?.url || commonsImage?.url || '')
        : (!fallbackFailed ? currentImageUrl : '');
    const imageCredit = legacy
        ? (storedMedia?.profileImage?.attribution || (commonsImage?.license ? commonsImage.license : ''))
        : '';"""

    new_image_block = """    const storedLegacyPortrait = legacy
        ? getLegacyCardPortrait(storedMedia, mediaSlug, legacyOverrideFailed)
        : null;
    const image = legacy
        ? (storedLegacyPortrait?.url || commonsImage?.url || '')
        : (!fallbackFailed ? currentImageUrl : '');
    const imageCredit = legacy
        ? (storedLegacyPortrait?.attribution || (commonsImage?.license ? commonsImage.license : ''))
        : '';"""

    text = replace_once(text, old_image_block, new_image_block, "legacy image selection")

    old_error_block = """                        onError={() => {
                            if (legacy && storedMedia?.profileImage?.url) {
                                setStoredMedia((current) => ({ ...current, profileImage: null }));
                            } else if (legacy && commonsImage) {
                                setCommonsImage(null);
                            } else {
                                setFallbackFailed(true);
                            }
                        }}"""

    new_error_block = """                        onError={() => {
                            if (legacy && LEGACY_CARD_PORTRAIT_OVERRIDES[mediaSlug] && storedLegacyPortrait?.url) {
                                setLegacyOverrideFailed(true);
                            } else if (legacy && storedLegacyPortrait?.url) {
                                setStoredMedia((current) => ({ ...current, profileImage: null }));
                            } else if (legacy && commonsImage) {
                                setCommonsImage(null);
                            } else {
                                setFallbackFailed(true);
                            }
                        }}"""

    text = replace_once(text, old_error_block, new_error_block, "image error handler")

    if text == original:
        print("No changes produced. No file written.")
        return 1

    backup = TARGET.with_name(
        TARGET.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    )
    shutil.copy2(TARGET, backup)
    TARGET.write_text(text, encoding="utf-8")

    print("Legacy card portrait overrides installed:")
    print("  James Hunt   <- gallery-5.jpg (trophy portrait)")
    print("  Niki Lauda   <- gallery-4.jpg (cap portrait)")
    print("  Nigel Mansell <- gallery-5.jpg (podium portrait)")
    print("Only DriverDirectoryCard.jsx was changed. Firestore and image files were not modified.")
    print(f"Backup: {backup}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}")
        raise SystemExit(1)
