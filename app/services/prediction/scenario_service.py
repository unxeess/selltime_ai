from app.services.explanations.scenario_compare import compare_price_scenarios


def compare_scenarios(base_payload: dict, prices: list[float]) -> list[dict]:
    return compare_price_scenarios(base_payload, prices)
