"""Address change simulation route."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class SimulateRequest(BaseModel):
    n: int = 1


@router.post("/simulate")
def simulate_changes(body: SimulateRequest):
    try:
        from services.simulator import AddressChangeSimulator
        sim = AddressChangeSimulator()
        results = sim.simulate_random_changes(n=min(body.n, 20))
        customer_ids = [r["customer_id"] for r in results if r]
        return {"simulated": len(customer_ids), "customer_ids": customer_ids}
    except Exception as e:
        import traceback
        return {"simulated": 0, "customer_ids": [], "error": str(e),
                "trace": traceback.format_exc()}
