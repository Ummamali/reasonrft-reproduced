"""Make changed copies of an image. None of the changes alters how many objects there are."""
from .settings import PASSES, VIEW_FOLDER, passes_for


def make_view(image, view):
    from PIL import Image, ImageEnhance, ImageOps
    image = image.convert("RGB")
    if view == "mirror":
        return ImageOps.mirror(image)
    if view == "bright":
        return ImageEnhance.Brightness(image).enhance(1.2)
    scale = {"zoom15": 1.5, "zoom20": 2.0}[view]
    return image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)


def view_file(file, view):
    """Where a view is saved. The original is used as it is."""
    if view == "original":
        return file
    return VIEW_FOLDER / view / f"{file.parent.name}_{file.stem}.png"


def make_views(questions, split):
    """Save the views this split needs. Returns the size of the largest original, in pixels."""
    from PIL import Image
    views = {PASSES[name][0] for name in passes_for(split)} - {"original"}
    largest = 0
    for q in questions:
        for file in q["images"]:
            with Image.open(file) as image:
                largest = max(largest, image.width * image.height)
                for view in views:
                    target = view_file(file, view)
                    if not target.exists():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        temp = target.with_suffix(".tmp")
                        make_view(image, view).save(temp, format="PNG")
                        temp.replace(target)
    return largest
