"""
tidy_2_0.py  -  puts the old 1.x files out of the way (moves them, never deletes).

Unzipping a new version over the old folder adds and replaces files but never
removes the old ones. So after unzipping 2.0 your folder still has the 1.9 copies
of files that 2.0 keeps in archive\\ (zones.py, agents.py, the old web page...).
They do no harm, but they make the folder confusing.

This script moves them:
  - a .py file at the top that also exists in archive\\  ->  archive\\old_copies\\
  - an old web file (anything in web\\ except the 2.0 page)  ->  archive\\web_old\\

It never touches results\\, data\\ or .env, and never deletes anything.
app.py runs it once by itself at start-up; you can also run it by hand:

    python tidy_2_0.py
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = os.path.join(HERE, "archive")
WEB = os.path.join(HERE, "web")
WEB_2_0 = {"index.html", "doom.css", "doom.js", "lightweight-charts.js"}   # 2.0.1: the chart library stays


def _move(src, folder):
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, os.path.basename(src))
    n = 1
    while os.path.exists(dst):                    # never overwrite: add a number instead
        base, ext = os.path.splitext(os.path.basename(src))
        dst = os.path.join(folder, f"{base}_{n}{ext}")
        n += 1
    shutil.move(src, dst)
    return os.path.relpath(dst, HERE)


def tidy(say=print):
    moved = []
    if os.path.isdir(ARCHIVE):
        for name in sorted(os.listdir(ARCHIVE)):
            top = os.path.join(HERE, name)
            if name.endswith(".py") and os.path.isfile(top):
                moved.append((name, _move(top, os.path.join(ARCHIVE, "old_copies"))))
    if os.path.isdir(WEB):
        for name in sorted(os.listdir(WEB)):
            path = os.path.join(WEB, name)
            if name not in WEB_2_0 and os.path.isfile(path):
                moved.append(("web/" + name, _move(path, os.path.join(ARCHIVE, "web_old"))))
    for old, new in moved:
        say(f"tidy: moved {old} -> {new}")
    return moved


if __name__ == "__main__":
    if not tidy():
        print("Nothing to tidy: the folder already looks like 2.0.")
