"""The user's three rock photos (Meta AI, coralline algae cover: medium / sparse / dense) -> tileable rock skins.
Crops the middle (the sparse one is a whole stone with darker edges), evens out the large-scale lighting,
then wraps the edges with the skill's half-offset blend. The originals stay in textures/source/orig-rock-*.jpg."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / '.agents/skills/make-aquarium-textures/scripts'))
from prepare_textures import seamless

CROP = {'medium': 0.08, 'sparse': 0.2, 'dense': 0.08}      # fraction cut from each side
for cid, c in CROP.items():
    img = Image.open(HERE / f'textures/source/orig-rock-{cid}.jpg').convert('RGB')
    s = img.width; k = int(s * c); img = img.crop((k, k, s - k, s - k)).resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(img).astype(float)
    lum = a.mean(2)
    low = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(90))).astype(float)
    a = a * (lum.mean() / np.maximum(low, 8))[..., None] ** 0.85            # flatten the photo's shading
    out = seamless(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    out.save(HERE / f'textures/source/rock-{cid}.jpg', quality=92)
    print(cid, 'ok')
