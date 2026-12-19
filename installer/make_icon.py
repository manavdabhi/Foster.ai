"""Generate installer/foster.ico: the Foster.ai gradient tile with a white hand skeleton.

Run with any Python that has Pillow:  python installer/make_icon.py
"""
import os
from PIL import Image, ImageDraw

SIZE = 512
# 21 MediaPipe hand landmarks (same shape as the web UI), in a 200x250 box
P = [(100, 232), (68, 208), (50, 182), (38, 156), (28, 132), (82, 142), (78, 106), (76, 80), (74, 56),
     (104, 136), (105, 96), (106, 68), (107, 42), (126, 142), (132, 106), (136, 80), (139, 58),
     (146, 154), (157, 128), (164, 108), (170, 88)]
E = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
     (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


def tile():
    # Diagonal emerald (#10B981) -> sky (#0EA5E9) gradient
    grad = Image.new("RGB", (SIZE, SIZE))
    a, b = (0x10, 0xB9, 0x81), (0x0E, 0xA5, 0xE9)
    px = grad.load()
    for y in range(SIZE):
        for x in range(SIZE):
            t = (x + y) / (2 * (SIZE - 1))
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=int(SIZE * 0.22), fill=255)
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    return img


def main():
    img = tile()
    d = ImageDraw.Draw(img)
    scale, ox, oy = 1.72, SIZE / 2 - 99 * 1.72, SIZE / 2 - 137 * 1.72
    pts = [(ox + x * scale, oy + y * scale) for x, y in P]
    for i, j in E:
        d.line([pts[i], pts[j]], fill=(255, 255, 255, 235), width=13)
    for k, (x, y) in enumerate(pts):
        r = 20 if k in (4, 8, 12, 16, 20) else 15
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "foster.ico")
    img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    img.save(out.replace(".ico", ".png"))
    print("wrote", out)


if __name__ == "__main__":
    main()
