"""Registry: schema name -> pydantic model. Adding a document type = adding one entry."""

from pydantic import BaseModel

from .invoice import Invoice
from .receipt import Receipt

SCHEMAS: dict[str, type[BaseModel]] = {
    "receipt": Receipt,
    "invoice": Invoice,
}


def get_schema(name: str) -> type[BaseModel]:
    try:
        return SCHEMAS[name]
    except KeyError:
        known = ", ".join(sorted(SCHEMAS))
        raise KeyError(f"Unknown schema '{name}'. Known schemas: {known}") from None
