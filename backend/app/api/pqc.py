import re
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.pqc.payment_protocol import run_benchmark, run_payment_demo

router = APIRouter(prefix="/pqc", tags=["post-quantum demo"])


class PaymentDemoRequest(BaseModel):
    amount: str = Field(default="250000.00", max_length=20)
    tamper_amount: str | None = Field(default="2500000.00", max_length=20, description="Change the amount after signing to show tamper detection; null to skip.")


def valid_amount(value: str, label: str) -> str:
    """Return a positive rupee amount with at most two decimals, or raise a 422 the UI can show as-is."""
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,15}(\.[0-9]{1,2})?", value) or Decimal(value) <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label} must be a positive number with at most 2 decimals, for example 250000.00",
        )
    return value


@router.post("/payment-demo")
def payment_demo(payload: PaymentDemoRequest | None = None) -> dict:
    payload = payload or PaymentDemoRequest()
    amount = valid_amount(payload.amount, "Amount")
    tamper_amount = None
    if payload.tamper_amount is not None:
        tamper_amount = valid_amount(payload.tamper_amount, "The attacker's amount")
        if Decimal(tamper_amount) == Decimal(amount):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The attacker's amount must differ from the original amount",
            )
    return run_payment_demo(amount=amount, tamper_amount=tamper_amount)


@router.get("/benchmark")
def benchmark(iterations: int = Query(default=200, ge=10, le=2000)) -> dict:
    return run_benchmark(iterations)
