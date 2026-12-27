def edit_image(img):
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np
    import cv2

    src = img.copy()
    a = np.array(src)
    # Remove the sliver of screen behind the bears, tracing around the fur.
    left = Image.new('L', img.size)
    d = ImageDraw.Draw(left)
    d.polygon([(0,295),(21,292),(24,301),(29,312),(35,319),(32,323),(25,327),(18,336),(13,347),(8,358),(7,370),(0,368)], fill=255)
    lm = np.array(left)
    clean = cv2.inpaint(a, lm, 5, cv2.INPAINT_TELEA)
    out = Image.fromarray(np.where(lm[...,None]>0, clean, a))

    # Clear the large foreground laptop and the clipped laptop behind it.
    mask = Image.new('L', img.size)
    d = ImageDraw.Draw(mask)
    d.polygon([(330,258),(441,258),(441,252),(470,251),(511,255),(511,358),(495,362),(501,387),(503,410),(497,416),(317,411),(312,404),(324,373),(328,359)], fill=255)
    m = np.asarray(mask)
    b = np.array(out)
    fill = b.copy()
    for y in range(251,417):
        for x in np.flatnonzero(m[y]):
            if y < 292:
                c = a[248,x].astype(float) + (y-248)*0.025
            else:
                yy = min(440, 417 + int((y-347)*0.12))
                c = a[yy,x].astype(float) * (0.82 + 0.18 * np.clip((y-311)/98,0,1))
            if 285 <= y < 353:
                t = np.clip((y-285)/68,0,1)
                wall = a[248,x].astype(float) * 0.95
                c = wall*(1-t) + c*t
            fill[y,x] = np.clip(c,0,255)
    alpha = np.minimum(np.array(mask.filter(ImageFilter.GaussianBlur(2.0))),m)
    out.paste(Image.fromarray(fill), (0,0), Image.fromarray(alpha))

    # Reuse the photographed laptop's perspective and material for two distinct units.
    box = (313,257,501,412)
    donor = src.crop(box)
    cut = Image.new('L', donor.size)
    ImageDraw.Draw(cut).polygon([(21,3),(174,3),(180,8),(178,107),(187,147),(187,151),(180,153),(3,147),(1,143),(15,108),(19,9)], fill=255)
    cut = cut.filter(ImageFilter.GaussianBlur(0.6))
    def place(x,y,w,h,darken):
        p = np.array(donor).astype(float)
        if darken:
            p[109:] *= 0.78
            s = p[18:99,29:169]
            s[:] = 0.73*s + np.array([12,25,41])
        tile = Image.fromarray(np.clip(p,0,255).astype(np.uint8)).resize((w,h),Image.Resampling.LANCZOS)
        out.paste(tile,(x,y),cut.resize((w,h),Image.Resampling.LANCZOS))
    place(413,274,96,105,True)
    place(316,288,106,110,False)
    return out
