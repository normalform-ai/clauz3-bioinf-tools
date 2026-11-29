"""What NCBI effects do, stated over the Entrez database they touch.

Every effect performs one :class:`EntrezQuery` per database it reads, so a
database policy covers every effect, including ones added later. ``elink``
reads two databases (``dbfrom`` and ``db``) and performs two events.
"""

from clauz3.events import Event


class EntrezQuery(Event):
    """Records from Entrez database ``db`` are read or searched."""

    db: str
