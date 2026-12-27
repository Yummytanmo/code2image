def edit_image(img):
    import numpy as np
    import cv2
    from PIL import Image

    src = np.asarray(img, dtype=np.float32)
    h, w = src.shape[:2]
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    xn, yn = (xx - 256) / 256, (yy - 150) / 150
    terms = np.stack([np.ones_like(xn), xn, yn, xn*xn, xn*yn, yn*yn], axis=-1)
    clean = ((yy < 57) | ((yy > 243) & (yy < 253)) | ((xx < 9) & (yy < 246)) | ((xx < 265) & (yy > 255) & (yy < 320))) & ((xx.astype(int) % 3 == 0) & (yy.astype(int) % 3 == 0))
    coeff = np.linalg.lstsq(terms[clean], src[clean], rcond=None)[0]
    wall = terms @ coeff

    def soft(a):
        a = np.clip(a, 0, 1)
        return a*a*(3-2*a)

    origins = [(94,145,76,74), (254,148,77,74), (414,152,76,74)]
    erase = np.zeros((h,w), np.float32)
    for x,y,rx,ry in origins:
        rim = np.sqrt(((xx-x)/rx)**2 + ((yy-y)/ry)**2)
        shade = np.sqrt(((xx-x-12)/99)**2 + ((yy-y-13)/82)**2)
        erase = np.maximum(erase, np.maximum(soft((1.17-rim)/0.14), soft((1.08-shade)/0.18)))
    out = src*(1-erase[...,None]) + wall*erase[...,None]

    scale = 0.71
    targets = [(72,120), (195,120), (134,249)]
    for (x,y,rx,ry), (tx,ty) in zip(origins, targets):
        shadow_r = np.sqrt(((xx-tx-6)/(rx*scale+3))**2 + ((yy-ty-7)/(ry*scale+2))**2)
        shadow = 0.22*soft((1.19-shadow_r)/0.39)
        out *= (1-shadow[...,None])
        mx = (xx-tx)/scale+x
        my = (yy-ty)/scale+y
        r = np.sqrt(((mx-x)/rx)**2 + ((my-y)/ry)**2)
        alpha = soft((1.045-r)/0.060)[...,None]
        cut = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out = out*(1-alpha) + cut*alpha

    return Image.fromarray(np.uint8(np.clip(np.rint(out), 0, 255)), 'RGB')
