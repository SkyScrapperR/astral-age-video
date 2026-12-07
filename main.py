"""Astral Age — make.fun entrypoint.

The video (video.mp4) and its judge sheet (keyframes.jpg) are built
ahead of time by build_video.py on the author's own machine, because
the grading sandbox has no video tools. This program only hands the
sheet in: it copies keyframes.jpg to $MAKEFUN_OUTPUT_DIR/entry.png
(fallback /output/entry.png) and prints that path.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    src = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src):
        raise SystemExit("keyframes.jpg missing next to main.py")
    if os.path.getsize(src) > 1048576:
        raise SystemExit("keyframes.jpg over the 1 MiB gate cap")
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
