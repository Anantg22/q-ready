from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.pqc.payment_protocol import run_benchmark, run_payment_demo

router = APIRouter(prefix="/pqc", tags=["post-quantum demo"])


class PaymentDemoRequest(BaseModel):
    amount: str = Field(default="250000.00", max_length=20)
    tamper_amount: str | None = Field(default="2500000.00", max_length=20, description="Change the amount after signing to show tamper detection; null to skip.")


@router.post("/payment-demo")
def payment_demo(payload: PaymentDemoRequest | None = None) -> dict:
    payload = payload or PaymentDemoRequest()
    return run_payment_demo(amount=payload.amount, tamper_amount=payload.tamper_amount)


@router.get("/benchmark")
def benchmark(iterations: int = Query(default=200, ge=10, le=2000)) -> dict:
    return run_benchmark(iterations)
