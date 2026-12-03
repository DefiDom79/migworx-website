"""photos.py - turns photos from a phone or camera into photos for the website.

First time only:   python3 -m pip install -r tools/requirements.txt

See what there is:  python3 tools/photos.py look new-photos
    Makes numbered sheets in look/ with every photo on them, iPhone photos (.heic) included. Open them and look before choosing.

Add one photo:      python3 tools/photos.py add PHOTO NAME --as room
    --as room    a photo in a project's room, or on Services or About. It keeps its shape: upright or sideways.
    --as cover   a project's main photo. NAME is the project's address; it makes NAME-cover and NAME-hero.
    --as work    a Before or In progress photo (square).
    --as slide   a photo in the slideshow on Home. Start NAME with slide-
    --focus 0.5,0.3   what to keep when the photo is trimmed: across, then down, from 0 to 1. The middle is 0.5,0.5.
    --replace    swap the photo that already has this name.

It turns the photo the right way up, sets the colours for the web, trims it to the site's shape, makes two sizes in photos/ and
leaves out everything hidden in the file, such as where it was taken. It never changes the original.
"""
import argparse
import io
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps
    from pillow_heif import register_heif_opener
except ImportError:
    sys.exit("The photo tools are not installed yet. Run:  python3 -m pip install -r tools/requirements.txt")
register_heif_opener()  # so iPhone .heic photos open

HERE = Path(__file__).resolve().parent.parent
PHOTOS, LOOK = HERE / "photos", HERE / "look"
KINDS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff"}
SHAPES = {"upright": ((4, 5), (1200, 800)), "sideways": ((3, 2), (1600, 900)), "square": ((1, 1), (800, 480)), "slide": ((5, 6), (1200, 800))}


def open_photo(path):
    """The photo the right way up, in the colours a web page expects."""
    im = Image.open(path)
    colours = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        white = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(white, im)
    im = im.convert("RGB")
    if colours:
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(colours)), ImageCms.createProfile("sRGB"))
        except ImageCms.PyCMSError:
            pass  # an odd colour profile: the photo is used as it is
    return im


def trim(im, shape, focus):
    (a, b), (w, h) = shape, im.size
    cw, ch = (round(h * a / b), h) if w / h > a / b else (w, round(w * b / a))
    left = min(max(round(focus[0] * w - cw / 2), 0), w - cw)
    top = min(max(round(focus[1] * h - ch / 2), 0), h - ch)
    return im.crop((left, top, left + cw, top + ch))


def save(im, name, kind, focus, replace):
    shape, widths = SHAPES[kind]
    old = [f for f in PHOTOS.glob(f"{name}-*.webp") if re.fullmatch(re.escape(name) + r"-\d{3,4}\.webp", f.name)]
    if old and not replace:
        sys.exit(f"There is already a photo called {name}. Pick another name, or add --replace to swap it.")
    cut = trim(im, shape, focus)
    for f in old:
        f.unlink()
    for w in sorted({min(w, cut.width) for w in widths}):
        small = cut if w == cut.width else cut.resize((w, round(cut.height * w / cut.width)), Image.LANCZOS)
        small.save(PHOTOS / f"{name}-{w}.webp", "WEBP", quality=80, method=6)
    kb = (PHOTOS / f"{name}-{w}.webp").stat().st_size / 1000
    print(f"Made {name}  ({kind}, {w} wide, {kb:.0f} KB)")
    if cut.width < min(widths):
        print(f"  Careful: this photo is small ({im.width} x {im.height}), so it may look soft. Ask for the original if there is one.")


def add(args):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", args.name) or (args.kind != "cover" and re.search(r"-\d{3,4}$", args.name)):
        sys.exit("The name must be small letters, numbers and hyphens, and must not end in a three or four figure number. Example: brighton-road-kitchen-1")
    if args.kind == "slide" and not args.name.startswith("slide-"):
        sys.exit("Start a slideshow photo's name with slide-  Example: slide-brighton-road")
    try:
        im = open_photo(args.photo)
    except OSError as e:
        sys.exit(f"{args.photo} cannot be opened as a photo: {e}")
    kind = "sideways" if im.width > im.height else "upright"
    if args.focus:
        focus = tuple(float(x) for x in args.focus.split(","))
        if len(focus) != 2 or not all(0 <= x <= 1 for x in focus):
            sys.exit("--focus needs two numbers from 0 to 1, like 0.5,0.3")
    else:
        focus = (0.5, 0.5) if args.kind in ("work", "slide") else (0.5, 0.45)
    if args.kind == "cover":
        save(im, args.name + "-cover", "upright", focus, args.replace)
        save(im, args.name + "-hero", kind, focus, args.replace)
    else:
        save(im, args.name, {"room": kind, "work": "square", "slide": "slide"}[args.kind], focus, args.replace)


def look(args):
    files = sorted((f for f in Path(args.folder).rglob("*") if f.suffix.lower() in KINDS), key=lambda f: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", f.name)])
    if not files:
        sys.exit(f"There are no photos in {args.folder}.")
    LOOK.mkdir(exist_ok=True)
    for f in LOOK.glob("sheet-*.jpg"):
        f.unlink()
    across, down, box, label = 4, 3, 480, 34
    font = ImageFont.load_default(22)
    for s in range(0, len(files), across * down):
        rows = -(-len(files[s:s + across * down]) // across)
        sheet = Image.new("RGB", (across * (box + 16) + 16, rows * (box + label + 16) + 16), "white")
        draw = ImageDraw.Draw(sheet)
        for i, f in enumerate(files[s:s + across * down]):
            x, y = 16 + (i % across) * (box + 16), 16 + (i // across) * (box + label + 16)
            try:
                im = open_photo(f)
            except Exception as e:
                draw.text((x, y), f"{s + i + 1}. {f.name}: cannot be opened", fill="black", font=font)
                print(f"{s + i + 1}. {f}: cannot be opened ({e})")
                continue
            size = f"{im.width} x {im.height}"
            im.thumbnail((box, box))
            sheet.paste(im, (x, y + label))
            draw.text((x, y), f"{s + i + 1}. {f.name}"[:40], fill="black", font=font)
            print(f"{s + i + 1}. {f}  {size}")
        out = LOOK / f"sheet-{s // (across * down) + 1}.jpg"
        sheet.save(out, quality=85)
        print(f"-> open {out.relative_to(HERE)}")


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = p.add_subparsers(required=True, metavar="look | add")
a = sub.add_parser("look", help="see every photo in a folder on numbered sheets")
a.add_argument("folder")
a.set_defaults(do=look)
a = sub.add_parser("add", help="make one web photo")
a.add_argument("photo")
a.add_argument("name")
a.add_argument("--as", dest="kind", required=True, choices=["room", "cover", "work", "slide"])
a.add_argument("--focus")
a.add_argument("--replace", action="store_true")
a.set_defaults(do=add)

if __name__ == "__main__":
    args = p.parse_args()
    args.do(args)
