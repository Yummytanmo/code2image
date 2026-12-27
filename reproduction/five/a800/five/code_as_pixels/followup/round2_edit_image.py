from PIL import Image, ImageDraw
import numpy as np

def edit_image(img):
    # Convert to numpy for easier manipulation
    img_np = np.array(img)
    
    # Define the mug's approximate bounding box (centered, width ~1/3 of image width)
    # The mug is roughly centered horizontally, and the sticker should be about 1/3 of mug's width
    mug_width = 200  # Approximate width of the mug in pixels
    sticker_radius = int(mug_width / 3) // 2  # About 1/3 of mug's width
    
    # Calculate center of the mug (approximate)
    mug_center_x = 300  # Approximate center x
    mug_center_y = 400  # Approximate center y
    
    # Draw a circular gold sticker
    draw = ImageDraw.Draw(img)
    draw.ellipse([
        mug_center_x - sticker_radius, mug_center_y - sticker_radius,
        mug_center_x + sticker_radius, mug_center_y + sticker_radius
    ], fill=(255, 215, 0), outline=(255, 215, 0), width=2)
    
    return img
