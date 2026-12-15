import sys

import threading
from queue import Empty, Queue

from utils.error_logging import configure_error_logging

logger = configure_error_logging(__name__)

from matrix import utils, consts

commands = Queue()

def checkInput():
	for line in sys.stdin:
		commands.put(line.rstrip('\n'))

inputChecker = threading.Thread(target=checkInput, daemon=True)

inputChecker.start()

mode = ""
last_brightness_command = None
continuous_modes = (
	'clock',
	'weather',
	'screensaver',
)

try:
	while True:
		if mode in continuous_modes or mode.startswith((
			'brightness ',
			'pomodoro ',
			'countdown ',
			'stopwatch ',
		)):
			try:
				mode = commands.get_nowait()
			except Empty:
				pass
		else:
			mode = commands.get()

		if not mode.startswith('brightness '):
			last_brightness_command = None

		if mode == 'clock':
			utils.displayCurrentTime()
		elif mode.startswith('pomodoro '):
			_, end_timestamp, break_minutes = mode.split()
			utils.displayPomodoro(float(end_timestamp), int(break_minutes))
		elif mode.startswith('countdown '):
			_, end_timestamp = mode.split()
			utils.displayCountdown(float(end_timestamp))
		elif mode.startswith('stopwatchpaused '):
			_, elapsed_seconds = mode.split()
			utils.displayStopwatchElapsed(float(elapsed_seconds))
		elif mode.startswith('stopwatch '):
			_, start_timestamp, elapsed_seconds = mode.split()
			utils.displayStopwatch(float(start_timestamp), float(elapsed_seconds))
		elif mode.startswith('brightness '):
			if mode != last_brightness_command:
				_, brightness = mode.split()
				utils.setBrightness(int(brightness))
				last_brightness_command = mode
			utils.displayCurrentTime()
		elif mode == 'screensaver':
			utils.screenSaver()
		elif mode == 'weather':
			utils.displayWeather()
		elif mode == 'price':
			utils.price()
		elif 'disptext' in mode:
			localText = mode.removeprefix('disptext ')
			 # if localText.startswith()
			utils.dispText(localText, 5, 20, consts.GREEN, font=consts.largeFont)
		elif mode == 'logo':
			utils.dispLogo()
		elif 'revtext' in mode: #Added By CBA
			localText = mode.removeprefix('revtext ')
			utils.revtext(localText)
		else:
			if mode:
				logger.error("Unknown matrix command: %r", mode)
			utils.clearScreen()

except KeyboardInterrupt:
	utils.clearScreen()
	sys.exit()
