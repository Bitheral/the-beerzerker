"""
    Author:  Nathan Dow / Bitheral
    Created: 24/10/2020
"""
import json
import consts
import datetime
import functools
import os
import shutil
import sys

# True when running in a browser (pygbag / WebAssembly)
IS_WEB = sys.platform == "emscripten"

# Browser storage is shared by every page on the same domain, so prefix our keys
WEB_STORAGE_PREFIX = "the-beerzerker:"

WEB_WORLD_SIZE = (960, 960)

logo = [
    "\n"
    "  _______ _    _ ______   ____  ______ ______ _____   ____________ _____  _  ________ _____\n",
    " |__   __| |  | |  ____| |  _ \|  ____|  ____|  __ \ |___  /  ____|  __ \| |/ /  ____|  __ \\\n",
    "    | |  | |__| | |__    | |_) | |__  | |__  | |__) |   / /| |__  | |__) | ' /| |__  | |__) |\n",
    "    | |  |  __  |  __|   |  _ <|  __| |  __| |  _  /   / / |  __| |  _  /|  < |  __| |  _  /\n",
    "    | |  | |  | | |____  | |_) | |____| |____| | \ \  / /__| |____| | \ \| . \| |____| | \ \\\n",
    "    |_|  |_|  |_|______| |____/|______|______|_|  \_\/_____|______|_|  \_\_|\_\______|_|  \_\\\n",
    "\n\n",
    "=========================================================================================================\n"
]


# The GUI rebuilds its elements every frame, so files are only read from disk once.
# Do not modify what these return, copy it first.
@functools.lru_cache(maxsize=None)
def load_image(path):
    import pygame
    return pygame.image.load(path)


@functools.lru_cache(maxsize=None)
def load_font(path, size):
    import pygame
    return pygame.font.Font(path, size)


@functools.lru_cache(maxsize=None)
def load_sound(path):
    import pygame
    return pygame.mixer.Sound(path)


# Size of the primary monitor, or None if it is unknown
def get_monitor_size():
    if sys.platform == "win32":
        import ctypes
        return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
    if sys.platform == "linux":
        import re
        displays = os.popen('xrandr | grep " connected primary"').read()
        match = re.search(r"(\d+)x(\d+)\+", displays)
        if match:
            return int(match.group(1)), int(match.group(2))
    return None


# Size of the game in the browser. It has the same shape as the page (or iframe) it is in,
# and is never smaller than the menus need. The browser scales it to the real size.
def get_web_window_size():
    from platform import window
    page_width, page_height = int(window.innerWidth), int(window.innerHeight)
    if page_width <= 0 or page_height <= 0:
        return 1280, 720

    aspect = page_width / page_height
    width = max(round(720 * aspect), 960)
    return width, max(round(width / aspect), 480)


# Surface the game world is drawn on. On desktop that is the window itself.
# In the browser it is a square like the maps, and the camera shows a part of it.
@functools.lru_cache(maxsize=None)
def get_web_world_surface():
    import pygame
    return pygame.Surface(WEB_WORLD_SIZE).convert()


def get_world_surface():
    if IS_WEB:
        return get_web_world_surface()
    import pygame
    return pygame.display.get_surface()


# Save files. In the browser the file system is wiped on every page load,
# so localStorage is used instead.
def read_save(path):
    if IS_WEB:
        from platform import window
        try:
            value = window.localStorage.getItem(WEB_STORAGE_PREFIX + path)
        except Exception as e:  # Storage can be blocked by the browser
            consts.LOGGER.warning("Valhalla", f"Browser storage is unavailable: {e}")
            return None
        return None if value is None else str(value)

    if not os.path.exists(path):
        return None
    with open(path, "r") as file:
        return file.read()


def write_save(path, text):
    if IS_WEB:
        from platform import window
        try:
            window.localStorage.setItem(WEB_STORAGE_PREFIX + path, text)
        except Exception as e:
            consts.LOGGER.warning("Valhalla", f"Browser storage is unavailable: {e}")
        return

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w") as file:
        file.write(text)


def load_high_score():
    try:
        consts.high_score = int(read_save("data/score.dat") or 0)
    except ValueError:
        consts.high_score = 0


# Only writes when the score has been beaten, so a worse run can't wipe it
def save_high_score():
    if consts.score > consts.high_score:
        consts.high_score = consts.score
        write_save("data/score.dat", str(consts.score))


def open_url(url):
    if IS_WEB:
        from platform import window
        window.open(url, "_blank")
    else:
        import webbrowser
        webbrowser.open(url)


class Image:
    def __init__(self, img_path, position=(0, 0), transparency=True):
        import pygame
        self.img = load_image(img_path).copy()
        self.pos = position
        self.area = (self.pos[0], self.pos[1], 32, 32)
        if transparency:
            self.img.set_colorkey(self.img.get_at((0, 0)), pygame.RLEACCEL)

    def render(self):
        return self.img.convert_alpha()

    def get_pos(self):
        return self.pos

    def get_size(self):
        return self.img.get_size()

    def set_pos(self, pos):
        self.pos = pos


# Code taken from pygame wiki
# https://www.pygame.org/wiki/Spritesheet
#
# Originally taken from www.scriptefun.com/transcript-2-using-sprite-sheets-and-drawing-the-background
# and adjusted but website is no longer active
class Spritesheet:
    def __init__(self, filename):
        import pygame
        try:
            self.sheet = load_image(filename)
        except pygame.error as message:
            consts.LOGGER.error("Valhalla", f"Unable to load image as a spritesheet: {filename}")

    # Load a specific image from a specific rectangle
    def image_at(self, rectangle, colorkey=None):
        import pygame
        "Loads image from x,y,x+offset,y+offset"
        rect = pygame.Rect(rectangle)
        image = pygame.Surface(rect.size)
        image.blit(self.sheet, (0, 0), rect)
        if colorkey is not None:
            if colorkey == -1:
                image.set_colorkey(image.get_at((0, 0)), pygame.RLEACCEL)
            else:
                image.set_colorkey(colorkey, pygame.RLEACCEL)
        return image.convert_alpha()

    # Load a whole bunch of images and return them as a list
    def images_at(self, rects, colorkey=None):
        "Loads multiple images, supply a list of coordinates"
        return [self.image_at(rect, colorkey) for rect in rects]

    # Load a whole strip of images
    def load_strip(self, rect, image_count, colorkey=None):
        "Loads a strip of images and returns them as a list"
        tups = [(rect[0] + rect[2] * x, rect[1], rect[2], rect[3])
                for x in range(image_count)]
        return self.images_at(tups, colorkey)


# Mouse class
# Simply used for mouse position
# Will probably be removed in future.
class Mouse:

    def __init__(self):
        self.pos = (0, 0)

    def update(self, pos):
        self.pos = pos

    def get_pos(self):
        return self.pos


# Logger class
# Used for logging what's happening with the game.
class Logger:

    def __init__(self):
        self.time = datetime.datetime.now()
        self.file = open("log.txt", "w")
        self.file.writelines(logo)
        for line in logo:
            print(line[:-1])
        self.date = {}

    # Write log message to file and console - No logger decorations
    def write_message(self, message):
        self.file.write(message + "\n")
        print(message)

    # Write log message to file and console based on log type and component
    def log(self, log, component, message):
        self.time = datetime.datetime.now()
        date = {
            "year": self.time.year,
            "month": self.time.month,
            "day": self.time.day,
            "hour": self.time.hour,
            "minute": self.time.minute,
            "second": self.time.second
        }
        self.date = date
        hour = f"0{date['hour']}" if date['hour'] < 10 else str(date['hour'])
        minute = f"0{date['minute']}" if date['minute'] < 10 else str(date['minute'])
        second = f"0{date['second']}" if date['second'] < 10 else str(date['second'])

        line = f"[{hour}:{minute}:{second}][{log.upper()}][{component.upper()}]: {message}"
        self.write_message(line)  # self.file.write(line + "\n")

    # Simply logs to file/console as debug
    def debug(self, component, message):
        self.log("debug", component, message)

    # Simply logs to file/console as info
    def info(self, component, message):
        self.log("info", component, message)

    # Simply logs to file/console as warning
    def warning(self, component, message):
        self.log("warning", component, message)

    # Simply logs to file/console as error
    def error(self, component, message):
        self.log("error", component, message)

    # Stops logging to file and console, reserved for program quit
    def stop(self):
        self.info("VALHALLA", "Stopping...")
        month = f"0{self.date['month']}" if self.date['month'] < 10 else str(self.date['month'])
        day = f"0{self.date['day']}" if self.date['day'] < 10 else str(self.date['day'])
        hour = f"0{self.date['hour']}" if self.date['hour'] < 10 else str(self.date['hour'])
        minute = f"0{self.date['minute']}" if self.date['minute'] < 10 else str(self.date['minute'])
        second = f"0{self.date['second']}" if self.date['second'] < 10 else str(self.date['second'])
        self.file.close()

        # Move log file to logs folder and rename to current date and time
        if not os.path.exists("logs"):
            os.mkdir("logs")
        shutil.move("log.txt", f"logs/")
        os.rename("logs/log.txt",
                  f"logs/{self.date['year']}-{month}-{day} {hour}-{minute}-{second}.txt")


# Stops all processes for the game
def quit_game():
    import sys
    consts.running = False
    consts.LOGGER.info("Pygame", "Stopping...")
    consts.LOGGER.stop()
    sys.exit()


# Constrains a value between a minimum and maximum value.
#
# Taken from p5.js
# https://github.com/processing/p5.js/blob/main/src/math/calculation.js#L111

def constrain(value, low, high):
    return max(min(value, high), low)


# Remaps a number from one range to another
#
# Taken from p5.js and modified to fit python
# https://github.com/processing/p5.js/blob/main/src/math/calculation.js#L450

def bind(value, currentStart, currentStop, targetStart, targetStop, withinBounds):
    new_value = (value - currentStart) / (currentStop - currentStart) * (targetStop - targetStart) + targetStart
    if not withinBounds:
        return new_value

    if targetStart < targetStop:
        return constrain(new_value, targetStart, targetStop)
    else:
        return constrain(new_value, targetStop, targetStart)


def lerp(start, stop, amount):
    return amount * (stop - start) + start


# Creates a settings file and uses
# settings template to initialize values
def create_settings_file():
    write_save("settings.json", json.dumps(consts.SETTINGS_TEMPLATE))

    consts.LOGGER.info("Valhalla", "Saving settings to file")


def fix_settings():
    for template_key in consts.SETTINGS_TEMPLATE:
        if template_key not in consts.SETTINGS:
            consts.SETTINGS[template_key] = consts.SETTINGS_TEMPLATE[template_key]


# Saves any value in settings constant
# to settings file
def save_to_settings_file():
    fix_settings()
    write_save("settings.json", json.dumps(consts.SETTINGS))

    consts.LOGGER.info("Valhalla", "Saving settings to file")


# Loads settings file if can be found
# Once loaded, checks if all values can
# be found, if not, will restore the value
# from the settings template constant
def load_settings_file():
    try:
        consts.LOGGER.info("Valhalla", "Loading settings from file")
        consts.SETTINGS = json.loads(read_save("settings.json") or "{}")
        consts.LOGGER.info("Valhalla", "Finished loading setting from file")
    except (IOError, ValueError) as e:
        consts.LOGGER.error("Valhalla", f"An error occurred: {e}")
    finally:
        fix_settings()

        # Keeps the game resolution between 800x600 and the size of the monitor
        monitor = get_monitor_size()
        if monitor is not None:
            resolution = consts.SETTINGS['RESOLUTION']
            resolution['WIDTH'] = min(max(resolution['WIDTH'], 800), monitor[0])
            resolution['HEIGHT'] = min(max(resolution['HEIGHT'], 600), monitor[1])

        save_to_settings_file()


def load_manifest_file():
    with open("manifest.json", "r") as file:
        consts.LOGGER.info("Valhalla", "Loading manifest")
        consts.MANIFEST = json.load(file)
    file.close()
    consts.LOGGER.info("Valhalla", "Finished loading manifest from file")

class ValhallaException(Exception):
    pass
