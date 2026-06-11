"""Receipt schema. The pydantic model doubles as the JSON Schema given to the LLM."""

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str = Field(description="Item name as printed on the receipt")
    quantity: float | None = Field(default=None, description="Quantity, if printed")
    unit_price: float | None = Field(default=None, description="Price per unit, if printed")
    total_price: float | None = Field(default=None, description="Total price for this line")


class Receipt(BaseModel):
    merchant_name: str = Field(description="Store or merchant name, usually the first line")
    merchant_address: str | None = Field(default=None, description="Street address, if printed")
    date: str | None = Field(
        default=None, description="Purchase date in ISO format YYYY-MM-DD"
    )
    time: str | None = Field(default=None, description="Purchase time HH:MM, if printed")
    currency: str | None = Field(
        default=None, description="ISO 4217 currency code, e.g. EUR, USD, inferred from symbols"
    )
    items: list[LineItem] = Field(default_factory=list, description="Purchased line items")
    subtotal: float | None = Field(default=None, description="Subtotal before tax, if printed")
    tax: float | None = Field(default=None, description="Tax / VAT / IVA amount, if printed")
    total: float | None = Field(description="Grand total paid")
    payment_method: str | None = Field(
        default=None, description="One of: cash, card, other — if determinable"
    )
