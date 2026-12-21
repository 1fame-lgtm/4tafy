"""4tafy — lecteur de musique open source façon Spotify, en Python."""
import os as _os

# AVANT tout import de numpy / scipy : leur bibliothèque de calcul (OpenBLAS) réserve sinon une zone mémoire
# par fil du processeur (12 ici) → ~700 Mo pris au démarrage pour rien. 2 fils suffisent à 4tafy.
for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    _os.environ.setdefault(_k, "2")
from .config import APP_NAME, VERSION  # noqa: F401
