"""What NCBI effects do, stated over the Entrez database they touch.

Every effect performs one :class:`EntrezQuery` per database it reads, so a
database policy covers every effect, including ones added later. ``elink``
reads two databases (``dbfrom`` and ``db``) and performs two events.
"""

from cz3tools.biocore.trusted.events import ServiceQuery


class EntrezQuery(ServiceQuery):
    """Records from Entrez database ``db`` are read or searched.

    >>> EntrezQuery("gene").service
    'ncbi'
    """

    service = "ncbi"
    db: str
