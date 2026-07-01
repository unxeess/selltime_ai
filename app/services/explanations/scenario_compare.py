from app.services.prediction.inference import InferenceService


def compare_price_scenarios(base_payload: dict, prices: list[float]) -> list[dict]:
    inference = InferenceService()
    scenarios = []
    for price in prices:
        payload = dict(base_payload)
        payload["price"] = price
        predicted_days = inference.predict_single(payload)
        scenarios.append(
            {
                "price": price,
                "predicted_days": predicted_days,
            }
        )
    return scenarios
