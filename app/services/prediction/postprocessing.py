def map_speed_class(predicted_days: float) -> str:
    if predicted_days <= 7:
        return "fast"
    if predicted_days <= 21:
        return "medium"
    return "slow"


def liquidity_score(predicted_days: float) -> float:
    score = max(1.0, 100.0 - predicted_days * 1.6)
    return round(score, 2)


def confidence_interval(predicted_days: float) -> tuple[float, float]:
    margin = max(1.0, predicted_days * 0.15)
    low = max(0.5, predicted_days - margin)
    high = predicted_days + margin
    return round(low, 2), round(high, 2)