"""Put the installed Clauz3's stdlib filesystem library on the import path.

``pdb_alphafold`` declares ``cz3tools.filesystem``'s ``Write`` event. At the
repository root so ``just doctest`` loads it too.
"""

import sys
from pathlib import Path

import clauz3

sys.path.append(str(Path(clauz3.__file__).parent / "stdlib" / "filesystem"))
