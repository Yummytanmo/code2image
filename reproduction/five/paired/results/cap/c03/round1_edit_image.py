from PIL import Image, ImageDraw, ImageFilter
import numpy as np


def edit_image(img):
    # Isolate the amber vase and recolor it for the back row.
    w, h = 76, 169
    y = np.arange(h) + 266
    rows = [266, 268, 270, 273, 278, 285, 297, 308, 315, 321, 326, 333, 342, 351, 364, 377, 390, 403, 413, 420, 423, 427, 430, 432, 434]
    left = [154, 129, 129, 134, 138, 141, 142, 141, 138, 130, 122, 116, 112, 110, 110, 112, 116, 122, 129, 133, 132, 131, 134, 141, 154]
    right = [154, 179, 180, 174, 171, 168, 166, 166, 170, 177, 185, 191, 193, 191, 191, 192, 190, 185, 179, 176, 176, 177, 174, 168, 154]
    x = np.arange(w)[None, :] + 109
    l = np.interp(y, rows, left)[:, None]
    r = np.interp(y, rows, right)[:, None]
    alpha = np.clip(np.minimum(x - l, r - x) + 0.65, 0, 1)
    alpha[[0, -1]] = 0
    src = np.asarray(img.crop((109, 266, 185, 435)), dtype=np.float32)
    lum = src @ np.array([0.25, 0.63, 0.12], dtype=np.float32)
    tint = np.clip((242 - lum) / 115, 0, 1) * np.clip(lum / 70, 0.28, 1)
    rgb = lum[:, :, None] + tint[:, :, None] * np.array([25, -9, 17])
    rgb = 0.94 * rgb + 0.06 * src
    tile = Image.fromarray(np.dstack((np.clip(rgb, 0, 255), alpha * 255)).astype(np.uint8), 'RGBA')
    tile = tile.resize((65, 143), Image.Resampling.LANCZOS)
    layer = Image.new('RGBA', img.size)
    layer.paste(tile, (66, 208))

    # Keep the original blue and amber vases in front of the new vase.
    front = Image.new('L', img.size)
    d = ImageDraw.Draw(front)
    d.polygon([(28,270),(87,269),(81,275),(76,282),(72,292),(70,306),(72,319),(77,325),(85,330),(92,337),(97,348),(100,363),(99,387),(91,413),(78,447),(30,449),(33,437),(24,417),(15,390),(13,365),(14,350),(21,340),(30,332),(39,326),(43,319),(44,304),(42,288),(37,278)], fill=255)
    d.polygon([(127,268),(182,268),(174,275),(170,282),(167,295),(167,308),(170,317),(178,323),(187,328),(194,337),(198,350),(198,380),(185,423),(170,433),(130,432),(133,421),(121,407),(114,391),(110,373),(109,360),(111,347),(116,336),(124,329),(134,324),(139,318),(142,308),(142,294),(139,283),(135,275)], fill=255)
    protect = np.asarray(front.filter(ImageFilter.GaussianBlur(0.55)), dtype=np.float32) / 255
    a = np.asarray(layer.getchannel('A'), dtype=np.float32) * (1 - protect)
    layer.putalpha(Image.fromarray(np.rint(a).astype(np.uint8)))

    yy, xx = np.ogrid[:img.height, :img.width]
    shadow = 29 * np.exp(-0.5 * (((xx - 110) / 20) ** 2 + ((yy - 350) / 2.8) ** 2))
    shadow *= 1 - protect
    shade = Image.new('RGBA', img.size, (86, 70, 68, 0))
    shade.putalpha(Image.fromarray(shadow.astype(np.uint8)))
    return Image.alpha_composite(Image.alpha_composite(img.convert('RGBA'), shade), layer).convert('RGB')
