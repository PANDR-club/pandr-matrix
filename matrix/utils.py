from matrix import consts, initialise
from rgbmatrix import graphics, RGBMatrix, RGBMatrixOptions
import json
import time

from PIL import Image, ImageDraw, ImageFont
import string # Added By CBA
from datetime import datetime # Added by CBA
from urllib.error import URLError
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from utils.error_logging import configure_error_logging

logger = configure_error_logging(__name__)

WEATHER_LOCATION = "Dorchester"
WEATHER_REFRESH_SECONDS = 600
WEATHER_RETRY_SECONDS = 60
_weather_data = None
_weather_next_fetch = 0.0
_weather_stale = False
_weather_logo = None
_weather_logo_checked = False
_screensaver_logo = None
_screensaver_logo_checked = False

# Clears matrix
def clearScreen():
    initialise.rgbMatrix.Clear()

def setBrightness(brightness):
    brightness = max(0, min(initialise.MAX_BRIGHTNESS, int(brightness)))
    initialise.rgbMatrix.brightness = brightness
    initialise.current_brightness = brightness
    try:
        initialise.save_brightness(brightness)
    except OSError:
        logger.exception("Could not save brightness setting; applied brightness for this run")
    return brightness

# Displays given text to the matrix
def dispText(text, posx, posy, colour, font=consts.smallFont):
    initialise.canvas.Clear()
    graphics.DrawText(initialise.canvas, font, posx, posy, colour, text)
    initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)

def displayCurrentTime():
    current_text = datetime.now().astimezone().strftime("%H:%M:%S")
    dispText(current_text, 64 - len(current_text) * 5, 38, consts.GREEN, font=consts.largeFont)
    time.sleep(0.25)

def _read_json(url):
    request = Request(url, headers={"User-Agent": "pandr-matrix-weather/1.0"})
    with urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))

def _fetch_weather_data():
    geocoding_url = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode({
        "name": WEATHER_LOCATION,
        "count": 10,
        "language": "en",
        "format": "json",
    })
    locations = _read_json(geocoding_url).get("results", [])
    location = next(
        (
            result for result in locations
            if result.get("country_code") == "GB"
            and "dorset" in " ".join(
                str(result.get(key, "")) for key in ("admin1", "admin2", "admin3")
            ).lower()
        ),
        None,
    )
    if location is None:
        raise ValueError("Dorchester, Dorset was not found by the weather service.")

    forecast_url = "https://api.open-meteo.com/v1/forecast?" + urlencode({
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "daily": "temperature_2m_min,temperature_2m_max,precipitation_probability_max",
        "forecast_days": 1,
        "timezone": "auto",
    })
    forecast = _read_json(forecast_url)
    current = forecast["current"]
    daily = forecast["daily"]
    return {
        "temperature": round(float(current["temperature_2m"])),
        "code": int(current["weather_code"]),
        "wind_speed": float(current["wind_speed_10m"]),
        "minimum": round(float(daily["temperature_2m_min"][0])),
        "maximum": round(float(daily["temperature_2m_max"][0])),
        "rain": int(daily["precipitation_probability_max"][0]),
    }

def _get_weather_data():
    global _weather_data, _weather_next_fetch, _weather_stale

    now = time.monotonic()
    if now >= _weather_next_fetch:
        try:
            _weather_data = _fetch_weather_data()
            _weather_stale = False
            _weather_next_fetch = now + WEATHER_REFRESH_SECONDS
        except (
            URLError,
            TimeoutError,
            OSError,
            HTTPException,
            json.JSONDecodeError,
            KeyError,
            TypeError,
            UnicodeDecodeError,
            ValueError,
        ):
            logger.exception("Weather data fetch failed")
            _weather_next_fetch = now + WEATHER_RETRY_SECONDS
            _weather_stale = _weather_data is not None
    return _weather_data

def _weather_description(code):
    if code == 0:
        return "SUNNY"
    if code == 1:
        return "MOSTLY SUN"
    if code == 2:
        return "PART CLOUD"
    if code == 3:
        return "CLOUDY"
    if code in (45, 48):
        return "FOG"
    if 51 <= code <= 57:
        return "DRIZZLE"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "RAIN"
    if 71 <= code <= 77 or code in (85, 86):
        return "SNOW"
    if code >= 95:
        return "STORM"
    return "WEATHER"

def _draw_weather_cloud(canvas):
    color = consts.WHITE
    graphics.DrawCircle(canvas, 7, 34, 4, color)
    graphics.DrawCircle(canvas, 12, 31, 5, color)
    graphics.DrawCircle(canvas, 17, 34, 3, color)
    graphics.DrawLine(canvas, 4, 37, 20, 37, color)

def _draw_weather_icon(canvas, code):
    if code <= 1:
        color = consts.YELLOW
        graphics.DrawCircle(canvas, 12, 32, 4, color)
        graphics.DrawLine(canvas, 12, 24, 12, 21, color)
        graphics.DrawLine(canvas, 12, 40, 12, 43, color)
        graphics.DrawLine(canvas, 4, 32, 1, 32, color)
        graphics.DrawLine(canvas, 20, 32, 23, 32, color)
        graphics.DrawLine(canvas, 6, 26, 4, 24, color)
        graphics.DrawLine(canvas, 18, 38, 20, 40, color)
        graphics.DrawLine(canvas, 18, 26, 20, 24, color)
        graphics.DrawLine(canvas, 6, 38, 4, 40, color)
        return

    _draw_weather_cloud(canvas)
    if code == 2:
        graphics.DrawCircle(canvas, 5, 27, 3, consts.YELLOW)
    elif 45 <= code <= 48:
        for y in (40, 43):
            graphics.DrawLine(canvas, 3, y, 21, y, consts.TURQUOISE)
    elif 51 <= code <= 67 or 80 <= code <= 82:
        for x in (7, 13, 19):
            graphics.DrawLine(canvas, x, 40, x - 2, 44, consts.BLUE)
    elif 71 <= code <= 77 or code in (85, 86):
        for x in (7, 14, 20):
            graphics.DrawLine(canvas, x - 2, 42, x + 2, 42, consts.WHITE)
            graphics.DrawLine(canvas, x, 40, x, 44, consts.WHITE)
    elif code >= 95:
        graphics.DrawLine(canvas, 13, 39, 9, 44, consts.YELLOW)
        graphics.DrawLine(canvas, 9, 44, 13, 44, consts.YELLOW)
        graphics.DrawLine(canvas, 13, 44, 10, 48, consts.YELLOW)

def _draw_weather_logo(canvas):
    global _weather_logo, _weather_logo_checked
    if not _weather_logo_checked:
        _weather_logo_checked = True
        try:
            with Image.open("logo.png") as image:
                _weather_logo = image.convert("RGBA")
            _weather_logo.thumbnail((18, 18))
        except OSError:
            logger.exception("Unable to load weather display logo")
            _weather_logo = None

    if _weather_logo is None:
        graphics.DrawText(canvas, consts.smallFont, 119, 9, consts.RED, "!")
        return

    for y in range(_weather_logo.height):
        for x in range(_weather_logo.width):
            red, green, blue, alpha = _weather_logo.getpixel((x, y))
            if alpha > 16:
                canvas.SetPixel(110 + x, y, red, green, blue)

def _draw_weather_error():
    initialise.canvas.Clear()
    graphics.DrawText(initialise.canvas, consts.medFont, 0, 20, consts.RED, "WEATHER")
    graphics.DrawText(initialise.canvas, consts.medFont, 0, 36, consts.WHITE, "UNAVAILABLE")
    graphics.DrawText(initialise.canvas, consts.smallFont, 0, 52, consts.WHITE, "CHECK NETWORK")
    _draw_weather_logo(initialise.canvas)
    initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)

def displayWeather():
    data = _get_weather_data()
    if data is None:
        _draw_weather_error()
        time.sleep(1)
        return

    initialise.canvas.Clear()
    graphics.DrawText(initialise.canvas, consts.smallFont, 0, 9, consts.GREEN, "DORCHESTER")
    _draw_weather_logo(initialise.canvas)
    if _weather_stale:
        graphics.DrawText(initialise.canvas, consts.smallFont, 100, 9, consts.RED, "!")

    _draw_weather_icon(initialise.canvas, data["code"])
    graphics.DrawText(
        initialise.canvas,
        consts.smallFont,
        26,
        23,
        consts.WHITE,
        _weather_description(data["code"]),
    )
    graphics.DrawText(
        initialise.canvas,
        consts.largeFont,
        28,
        47,
        consts.GREEN,
        str(data["temperature"]),
    )
    graphics.DrawCircle(initialise.canvas, 54, 33, 2, consts.GREEN)
    graphics.DrawText(initialise.canvas, consts.smallFont, 58, 44, consts.GREEN, "C")
    graphics.DrawText(
        initialise.canvas,
        consts.smallFont,
        0,
        62,
        consts.WHITE,
        f"LO{data['minimum']} HI{data['maximum']}",
    )
    graphics.DrawText(
        initialise.canvas,
        consts.smallFont,
        72,
        62,
        consts.TURQUOISE,
        f"RAIN:{data['rain']}%",
    )
    initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)
    time.sleep(1)

def _matrix_size():
    return (
        getattr(initialise.rgbMatrix, "width", 128),
        getattr(initialise.rgbMatrix, "height", 64),
    )

def _draw_screensaver_cloud(draw, left, top):
    draw.ellipse((left + 6, top + 2, left + 16, top + 12), fill="white")
    draw.ellipse((left + 12, top, left + 24, top + 12), fill="white")
    draw.ellipse((left + 18, top + 4, left + 30, top + 14), fill="white")
    draw.rectangle((left + 8, top + 8, left + 26, top + 16), fill="white")

def _draw_screensaver_icon(draw, left, top, data):
    code = data["code"]
    if data["wind_speed"] >= 28:
        draw.arc((left, top, left + 26, top + 10), start=10, end=180, fill=(120, 220, 255), width=1)
        draw.arc((left + 4, top + 8, left + 30, top + 18), start=10, end=180, fill=(120, 220, 255), width=1)
    elif 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:
        _draw_screensaver_cloud(draw, left, top)
        for offset in (8, 14, 20):
            draw.line(
                (left + offset, top + 18, left + offset - 2, top + 26),
                fill=(90, 160, 255),
                width=1,
            )
    else:
        _draw_screensaver_cloud(draw, left, top)

def _draw_screensaver_computer(draw, left, top):
    outline = (180, 220, 255)
    draw.rounded_rectangle(
        (left, top + 2, left + 26, top + 18),
        radius=2,
        outline=outline,
        width=1,
    )
    draw.rectangle((left + 4, top + 5, left + 22, top + 14), fill=(20, 40, 60))
    draw.rectangle((left + 9, top + 18, left + 17, top + 22), fill=outline)
    draw.rectangle((left + 6, top + 22, left + 20, top + 24), fill=outline)

def screenSaver():
    global _screensaver_logo, _screensaver_logo_checked

    width, height = _matrix_size()
    now = datetime.now().astimezone()
    data = _get_weather_data()
    image = Image.new("RGB", (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()

    draw.text((2, 1), now.strftime("%H:%M:%S"), fill=(0, 255, 0), font=font)
    temperature = "--" if data is None else str(data["temperature"])
    draw.text((2, 12), f"Dorchester {temperature}C", fill=(255, 255, 255), font=font)
    draw.text((2, 22), now.strftime("%a %d %b"), fill=(120, 200, 255), font=font)
    if data is not None:
        label = (
            "WIND"
            if data["wind_speed"] >= 28
            else {
                "MOSTLY SUN": "SUN",
                "PART CLOUD": "PARTLY",
                "CLOUDY": "CLOUD",
            }.get(_weather_description(data["code"]), _weather_description(data["code"])[:6])
        )
        draw.text((width - 42, 20), label, fill=(255, 255, 255), font=font)
        _draw_screensaver_icon(draw, width - 42, 2, data)
    else:
        draw.text((width - 48, 20), "No data", fill=(255, 255, 255), font=font)

    _draw_screensaver_computer(draw, width - 30, height - 28)

    if not _screensaver_logo_checked:
        _screensaver_logo_checked = True
        try:
            with Image.open("logo.png") as logo:
                _screensaver_logo = logo.convert("RGBA")
            _screensaver_logo.thumbnail((28, 28))
        except OSError:
            logger.exception("Unable to load screensaver logo")
            _screensaver_logo = None
    if _screensaver_logo is not None:
        image.paste(
            _screensaver_logo,
            (2, height - _screensaver_logo.height - 2),
            _screensaver_logo,
        )

    initialise.rgbMatrix.SetImage(image, 0, 0)
    time.sleep(1)

def price():
    width, height = _matrix_size()
    try:
        with Image.open("price.png") as source:
            image = source.convert("RGB")
        image.thumbnail((width, height))
    except OSError:
        logger.exception("Unable to load Mr. Price image")
        initialise.canvas.Clear()
        graphics.DrawText(initialise.canvas, consts.medFont, 0, 22, consts.RED, "PRICE IMAGE")
        graphics.DrawText(initialise.canvas, consts.medFont, 0, 40, consts.WHITE, "NOT FOUND")
        initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)
        return

    x = (width - image.width) // 2
    y = (height - image.height) // 2
    initialise.rgbMatrix.SetImage(image, x, y)

def displayPomodoro(end_timestamp, break_minutes):
    remaining = max(0, int(end_timestamp - time.time() + 0.999))
    timer_text = formatTimer(remaining)
    break_text = f"Break:{break_minutes:02}m"
    estimated_text = f"EST:{datetime.fromtimestamp(end_timestamp).strftime('%H:%M')}"
    drawTimer(timer_text, remaining == 0, break_text, estimated_text)
    time.sleep(0.25)

def displayCountdown(end_timestamp):
    remaining = max(0, int(end_timestamp - time.time() + 0.999))
    drawTimer(formatTimer(remaining), remaining == 0)
    time.sleep(0.25)

def displayStopwatch(start_timestamp, elapsed_seconds=0):
    elapsed = max(0, int(time.time() - start_timestamp + elapsed_seconds))
    drawTimer(formatTimer(elapsed))
    time.sleep(0.25)

def displayStopwatchElapsed(elapsed_seconds):
    drawTimer(formatTimer(elapsed_seconds))
    time.sleep(0.25)

def formatTimer(seconds):
    hours, remainder = divmod(max(0, int(seconds)), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"

def drawTimer(timer_text, strobe=False, left_text=None, right_text=None):
    initialise.canvas.Clear()

    if not strobe or int(time.monotonic() * 2) % 2 == 0:
        graphics.DrawText(initialise.canvas, consts.largeFont, 24, 38, consts.GREEN, timer_text)

    if left_text is not None:
        graphics.DrawText(initialise.canvas, consts.smallFont, 0, 61, consts.WHITE, left_text)
    if right_text is not None:
        graphics.DrawText(
            initialise.canvas,
            consts.smallFont,
            128 - len(right_text) * 6,
            61,
            consts.WHITE,
            right_text,
        )

    initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)

def dispLogo():
    width, height = _matrix_size()
    try:
        with Image.open("logo.png") as source:
            image = source.convert("RGB")
        image.thumbnail((50, 50))
    except OSError:
        logger.exception("Unable to load logo image")
        initialise.canvas.Clear()
        graphics.DrawText(initialise.canvas, consts.medFont, 0, 22, consts.RED, "LOGO IMAGE")
        graphics.DrawText(initialise.canvas, consts.medFont, 0, 40, consts.WHITE, "NOT FOUND")
        initialise.canvas = initialise.rgbMatrix.SwapOnVSync(initialise.canvas)
        return

    initialise.rgbMatrix.SetImage(image, (width - image.width) // 2, (height - image.height) // 2)
# Code By CBA
def revtext(text): # Reveal Text
	temp = ''
	for ch in text:
		for i in string.printable:
			if i == ch or ch == '':
				time.sleep(0.009)
				new_text = temp+i
				dispText(new_text,5,20,consts.GREEN)
				temp = temp + ch
				break
			else:
				time.sleep(0.009)
				new_text = temp + i
				dispText(new_text,5,20,consts.GREEN)
			time.sleep(0.03)
			
	time.sleep(1)
# End of Code By CBA

# if __name__ == "__main__":
#     # Flags
#     parser = argparse.ArgumentParser()
#     parser.add_argument('-t', '--text', required=True)
#     parser.add_argument('-x', '--posX', required=True)
#     parser.add_argument('-y', '--posY', required=True)

#     args = parser.parse_args()

#     try:
#         while True:
#             dispText(args.text, int(args.posX), int(args.posY), consts.RED)
#             consts.james = 99999

#     except KeyboardInterrupt:
#         initialise.rgbMatrix.Clear()
