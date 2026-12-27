def edit_image(img):
    from PIL import ImageDraw
    out = img.copy()
    ImageDraw.Draw(out).ellipse((211,207,301,297),fill=(220,159,48))
    return out
