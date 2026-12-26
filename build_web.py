"""
Builds the browser version of the game with pygbag.

    python -m pip install pygbag==0.9.3
    python build_web.py
    python build_web.py --out path/to/website/public/play/the-beerzerker

The result is a static site which can be hosted from any folder.
It has to be opened through a web server, opening index.html from disk does not work.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "the-beerzerker"
PACKAGES = "https://pygame-web.github.io/cdn/"
STAGE = ROOT / "build" / NAME

SOURCES = ["main.py", "consts.py", "enums.py", "game.py", "gui.py", "util.py", "manifest.json"]

# Left out of the download: documentation, and files the browser can't use
IGNORE = shutil.ignore_patterns("*.md", "*.wav", "*.ico", "*.gif", "*.psd", "audacity")


def stage():
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    for source in SOURCES:
        shutil.copy2(ROOT / source, STAGE / source)
    shutil.copytree(ROOT / "assets", STAGE / "assets", ignore=IGNORE)

    # pytmx is pure Python, so it can be shipped with the game
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--no-compile",
                    "--target", str(STAGE), "pytmx==3.32"], check=True)
    for info in STAGE.glob("*.dist-info"):
        shutil.rmtree(info)


# On http://localhost:8xxx pygbag looks for its packages on its own test server.
# Always using the public ones lets the build run on any local web server.
def use_public_packages(index):
    html = index.read_text(encoding="utf-8")
    anchor = "    await shell.source(main, callback=ui_callback)\n"
    if html.count(anchor) != 1:
        sys.exit("The pygbag page template has changed, update use_public_packages()")
    patch = ("    import aio.pep0723\n"
             "    for repo in aio.pep0723.Config.pkg_repolist:\n"
             f"        repo['-CDN-'] = '{PACKAGES}'\n\n")
    index.write_text(html.replace(anchor, patch + anchor), encoding="utf-8")


# Browsers draw an outline around the game once it is clicked
def hide_focus_outline(index):
    insert_before(index, "</style>", "    canvas { outline: none; }\n    ")


# pygbag only fits the canvas to the page once, right after starting the game. If the game
# has not set its size by then the canvas stays square, so fit it whenever its size changes.
def refit_canvas(index):
    insert_before(index, "</body>", """<script type="application/javascript">
    new MutationObserver(() => window.window_resize && window.window_resize())
        .observe(document.getElementById("canvas"), { attributeFilter: ["width", "height"] })
    </script>

""")


def insert_before(index, anchor, text):
    html = index.read_text(encoding="utf-8")
    if html.count(anchor) != 1:
        sys.exit(f"The pygbag page template has changed, could not find {anchor}")
    index.write_text(html.replace(anchor, text + anchor), encoding="utf-8")


def build():
    command = [sys.executable, "-m", "pygbag",
               "--width", "1280", "--height", "720",
               "--title", "The BeerZerker",
               "--icon", str(ROOT / "assets/textures/sprites/beer_bottle.png"),
               "--no_opt", "--build"]
    # pygbag prints emoji, which the default Windows console encoding can't show
    env = dict(os.environ, PYTHONUTF8="1")
    subprocess.run(command + [str(STAGE)], check=True, cwd=STAGE, env=env)

    output = STAGE / "build" / "web"
    # pygbag exits normally even if it could not download its page template
    if not (output / "index.html").is_file():
        sys.exit("pygbag did not create index.html, check the output above")
    use_public_packages(output / "index.html")
    hide_focus_outline(output / "index.html")
    refit_canvas(output / "index.html")
    return output


def main():
    parser = argparse.ArgumentParser(description="Builds the browser version of the game")
    parser.add_argument("--out", type=Path, help="folder to copy the finished build to")
    parser.add_argument("--serve", action="store_true", help="play the build at http://localhost:8000")
    args = parser.parse_args()

    stage()
    output = build()
    if args.out:
        shutil.copytree(output, args.out, dirs_exist_ok=True)
        output = args.out.resolve()
    print(f"\nWeb build is ready in {output}")

    if args.serve:
        print("Play it at http://localhost:8000 (Ctrl+C to stop)", flush=True)
        try:
            subprocess.run([sys.executable, "-m", "http.server", "8000", "--directory", str(output)])
        except KeyboardInterrupt:
            pass


main()
