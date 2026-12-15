import json
from pathlib import Path

DEFAULT_BRIGHTNESS = 70
MAX_BRIGHTNESS = 75
BRIGHTNESS_FILE = Path(__file__).with_name("brightness.json")


def load_brightness():
    try:
        settings = json.loads(BRIGHTNESS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return min(DEFAULT_BRIGHTNESS, MAX_BRIGHTNESS)

    brightness = settings.get("brightness") if isinstance(settings, dict) else None
    if type(brightness) is not int:
        raise ValueError(f"Invalid brightness setting in {BRIGHTNESS_FILE}")
    return max(0, min(MAX_BRIGHTNESS, brightness))


def save_brightness(brightness):
    brightness = max(0, min(MAX_BRIGHTNESS, int(brightness)))
    temporary_file = BRIGHTNESS_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps({"brightness": brightness}) + "\n",
        encoding="utf-8",
    )
    temporary_file.replace(BRIGHTNESS_FILE)
