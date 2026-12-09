"""Draws the Offload Verify logo (by abharfilms) and exports icon files.
Run: python assets/make_icon.py   -> assets/icon.png, icon.ico, icon.icns (icns on macOS only)"""
import os, subprocess, sys, shutil
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
S = 2048  # draw big, scale down for smooth edges


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    m = int(S * 0.098)  # macOS icon margin
    box = (m, m, S - m, S - m)
    rad = int((S - 2 * m) * 0.225)

    # shadow
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((box[0], box[1] + 30, box[2], box[3] + 30), rad, fill=(0, 0, 0, 140))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(40)))

    # background gradient (charcoal -> deep blue-black)
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        gd.line([(0, y), (S, y)], fill=lerp((44, 47, 58), (14, 15, 20), y / S) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, rad, fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    # memory card silhouette with clipped corner
    cx0, cy0, cx1, cy1 = int(S * .30), int(S * .22), int(S * .70), int(S * .76)
    cut = int(S * .10)
    card = [(cx0 + cut, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1), (cx0, cy0 + cut)]
    d.polygon(card, fill=(232, 234, 240, 255))
    # contacts
    pw, gap = int(S * .045), int(S * .022)
    x = cx0 + cut + int(S * .03)
    while x + pw < cx1 - int(S * .03):
        d.rounded_rectangle((x, cy0 + int(S * .04), x + pw, cy0 + int(S * .13)), 12, fill=(196, 160, 72, 255))
        x += pw + gap

    # green verified badge
    r = int(S * .17)
    bx, by = int(S * .66), int(S * .70)
    d.ellipse((bx - r - 22, by - r - 22, bx + r + 22, by + r + 22), fill=(14, 15, 20, 255))
    d.ellipse((bx - r, by - r, bx + r, by + r), fill=(38, 179, 90, 255))
    w = int(S * .045)
    pts = [(bx - r * .50, by + r * .02), (bx - r * .12, by + r * .40), (bx + r * .52, by - r * .36)]
    d.line(pts, fill=(255, 255, 255, 255), width=w, joint="curve")
    for p in (pts[0], pts[2]):
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=(255, 255, 255, 255))
    return img.resize((1024, 1024), Image.LANCZOS)


def main():
    icon = draw()
    png = os.path.join(HERE, "icon.png")
    icon.save(png)
    icon.save(os.path.join(HERE, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    if sys.platform == "darwin" and shutil.which("iconutil"):
        iset = os.path.join(HERE, "icon.iconset")
        os.makedirs(iset, exist_ok=True)
        for s in (16, 32, 128, 256, 512):
            icon.resize((s, s), Image.LANCZOS).save(os.path.join(iset, f"icon_{s}x{s}.png"))
            icon.resize((s * 2, s * 2), Image.LANCZOS).save(os.path.join(iset, f"icon_{s}x{s}@2x.png"))
        subprocess.run(["iconutil", "-c", "icns", iset, "-o", os.path.join(HERE, "icon.icns")], check=True)
        shutil.rmtree(iset)
    print("icons written to", HERE)


if __name__ == "__main__":
    main()
