"""Falla si en la foto real de la pantalla no se ve la canción (puntaje y letra pintada de celeste)."""
import sys

import numpy as np
from PIL import Image

mal = 0
for f in sys.argv[1:]:
    x = np.asarray(Image.open(f).convert("RGB")).astype(int)
    n = ((abs(x - (31, 158, 203))).max(2) < 24).mean() * 100
    print(f"{f}: {x.shape[1]}x{x.shape[0]}, celeste {n:.2f} %, brillo {x.mean():.0f}")
    mal |= n < .1
sys.exit(int(mal))
