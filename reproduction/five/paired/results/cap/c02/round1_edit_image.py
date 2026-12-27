from PIL import Image, ImageDraw, ImageFilter

def edit_image(img):
    out = img.copy()
    patch = img.crop((14, 254, 29, 276))
    mask = Image.new('L', (15, 22), 0)
    ImageDraw.Draw(mask).rectangle((0, 3, 10, 18), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.1))
    out.paste(patch, (0, 254), mask)
    return out
