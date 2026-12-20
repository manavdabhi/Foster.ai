"""Generate the Foster.ai logo: the emerald-to-sky gradient tile with the white
Material Symbols "sign_language" glyph, the same mark the web UI shows.

Writes installer/foster.ico (app, installer and window icon), installer/foster.png
and code/web/logo.png (favicon and loading screen).

    python installer/make_icon.py

Needs Pillow. Downloads the Material Symbols font (Apache 2.0) into installer/cache/
the first time.
"""
import os
import urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT_URL = ("https://raw.githubusercontent.com/google/material-design-icons/master/variablefont/"
            "MaterialSymbolsOutlined%5BFILL,GRAD,opsz,wght%5D.ttf")
FONT = os.path.join(HERE, "cache", "MaterialSymbolsOutlined.ttf")
GLYPH = "\uebe5"  # sign_language
SIZE = 1024
EMERALD, SKY = (0x10, 0xB9, 0x81), (0x0E, 0xA5, 0xE9)


def font(px):
    if not os.path.exists(FONT):
        os.makedirs(os.path.dirname(FONT), exist_ok=True)
        urllib.request.urlretrieve(FONT_URL, FONT)
    f = ImageFont.truetype(FONT, px)
    axes = {a["name"]: a for a in f.get_variation_axes()}
    want = {b"Fill": 0, b"Grade": 0, b"Optical size": 24, b"Weight": 500,
            "Fill": 0, "Grade": 0, "Optical size": 24, "Weight": 500}
    f.set_variation_by_axes([want.get(name, a["default"]) for name, a in axes.items()])
    return f


def logo(size=SIZE, margin=0.0):
    """Gradient rounded tile with the white glyph. margin leaves room for a glow."""
    tile = int(size * (1 - 2 * margin))
    off = (size - tile) // 2
    # Diagonal 0..255 ramp, top-left (emerald) to bottom-right (sky)
    grad = Image.new("L", (256, 256))
    grad.putdata([round((x + y) / 2) for y in range(256) for x in range(256)])
    grad = grad.resize((tile, tile), Image.BILINEAR)
    rgb = Image.composite(Image.new("RGB", (tile, tile), SKY), Image.new("RGB", (tile, tile), EMERALD), grad)
    mask = Image.new("L", (tile, tile), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tile - 1, tile - 1), radius=int(tile * 0.24), fill=255)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if margin:
        glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle((off, off + tile * 0.06, off + tile, off + tile * 1.06),
                                               radius=int(tile * 0.24), fill=(16, 185, 129, 150))
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(size * margin * 0.45)))
    img.paste(rgb, (off, off), mask)
    d = ImageDraw.Draw(img)
    f = font(int(tile * 0.62))
    x0, y0, x1, y1 = d.textbbox((0, 0), GLYPH, font=f)
    d.text((off + (tile - (x1 - x0)) / 2 - x0, off + (tile - (y1 - y0)) / 2 - y0), GLYPH, font=f, fill="white")
    return img


def main():
    plain = logo()
    ico = os.path.join(HERE, "foster.ico")
    plain.save(ico, sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    plain.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "foster.png"))
    logo(512, margin=0.12).resize((192, 192), Image.LANCZOS).save(os.path.join(ROOT, "code", "web", "logo.png"))
    print("wrote", ico)


if __name__ == "__main__":
    main()
