def edit_image(img):
    # Convert to numpy array for manipulation
    img_array = np.array(img)
    
    # Define the center of the mug's front face (approximate)
    # The mug is centered horizontally, so we use the middle of the image width
    # and a vertical position roughly at the center of the mug's height
    mug_width = img.width
    mug_height = img.height
    center_x = mug_width // 2
    center_y = mug_height // 2
    
    # Define the sticker's size (about one third of the mug's width)
    sticker_radius = int(mug_width * 0.33) // 2
    
    # Create a circular mask for the sticker
    mask = np.zeros((img.height, img.width), dtype=np.uint8)
    # Draw a circle on the mask
    cv2.circle(mask, (center_x, center_y), sticker_radius, 255, -1)
    
    # Create a gold color (RGB: 255, 215, 0)
    gold_color = np.array([255, 215, 0])
    
    # Apply the gold color to the mask region
    img_array[mask == 255] = gold_color
    
    # Convert back to PIL Image
    return Image.fromarray(img_array)
