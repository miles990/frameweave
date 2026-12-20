import cv2 as cv
import numpy as np
from PIL import Image, ImageOps


def read(path):
    with Image.open(path) as im:
        if getattr(im, "n_frames", 1) != 1 or im.mode not in ("RGB", "L", "RGBA", "LA"):
            raise ValueError("Expected single 8-bit RGB or grayscale photo")
        im = ImageOps.exif_transpose(im)
        alpha = (
            np.asarray(im.convert("RGBA"))[:, :, 3]
            if "A" in im.mode or "transparency" in im.info
            else None
        )
        return cv.cvtColor(np.asarray(im.convert("RGB")), cv.COLOR_RGB2BGR), alpha


def write(path, y, alpha):
    if alpha is not None:
        alpha = cv.resize(
            alpha, (y.shape[1], y.shape[0]), interpolation=cv.INTER_LINEAR
        )
        y = np.dstack([y, alpha])
    if not cv.imwrite(str(path), y):
        raise IOError("PNG write failed")
    result = cv.imread(str(path), cv.IMREAD_UNCHANGED)
    if not np.array_equal(result, y):
        raise ValueError("PNG round trip failed")
    return result[:, :, :3]


def upscale(net, x):
    # Keep neural activations bounded. Discard the overlap after inference.
    h, w = x.shape[:2]
    out = np.empty((2 * h, 2 * w, 3), np.uint8)
    for i in range(0, h, 512):
        for j in range(0, w, 512):
            a, b = max(0, i - 16), max(0, j - 16)
            tile = net.upsample(x[a : i + 528, b : j + 528])
            target = out[2 * i : 2 * i + 1024, 2 * j : 2 * j + 1024]
            u, v = 2 * (i - a), 2 * (j - b)
            target[:] = tile[u : u + target.shape[0], v : v + target.shape[1]]
    return out
