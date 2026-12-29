"""Falla si en ninguna de las fotos reales de cada grupo (separadas por coma) se ve la canción: letra pintada de celeste.
Son varias porque una sola puede caer justo cuando cambia la estrofa y todavía no hay nada pintado."""
import sys

import numpy as np
from PIL import Image

mal = 0
for grupo in sys.argv[1:]:
    bien = False
    for f in grupo.split(","):
        x = np.asarray(Image.open(f).convert("RGB")).astype(int)
        n = ((abs(x - (26, 130, 205))).max(2) < 24).mean() * 100
        print(f"{f}: {x.shape[1]}x{x.shape[0]}, celeste {n:.2f} %, brillo {x.mean():.0f}")
        bien |= n >= .1
    mal |= not bien
sys.exit(int(mal))
