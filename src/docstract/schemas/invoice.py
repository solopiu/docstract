"""Invoice schema."""

from pydantic import BaseModel, Field


class InvoiceLine(BaseModel):
    description: str = Field(description="Line description")
    quantity: float | None = Field(default=None)
    unit_price: float | None = Field(default=None)
    amount: float | None = Field(default=None, description="Line amount before tax")


class Party(BaseModel):
    name: str = Field(description="Company or person name")
    address: str | None = Field(default=None)
    vat_number: str | None = Field(
        default=None, description="VAT number / Partita IVA / USt-IdNr, if present"
    )


class Invoice(BaseModel):
    invoice_number: str = Field(description="Invoice number / numero fattura")
    issue_date: str | None = Field(default=None, description="Issue date, ISO YYYY-MM-DD")
    due_date: str | None = Field(default=None, description="Payment due date, ISO YYYY-MM-DD")
    seller: Party = Field(description="The party issuing the invoice")
    buyer: Party | None = Field(default=None, description="The party being billed")
    currency: str | None = Field(default=None, description="ISO 4217 code, e.g. EUR")
    lines: list[InvoiceLine] = Field(default_factory=list)
    subtotal: float | None = Field(default=None, description="Total before tax")
    tax: float | None = Field(default=None, description="VAT / IVA amount")
    total: float | None = Field(description="Total due, including tax")
