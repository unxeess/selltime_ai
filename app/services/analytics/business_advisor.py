def build_business_advice(prediction_result: dict) -> dict:
    predicted_days = float(prediction_result.get("predicted_days", 0) or 0)
    explanation = prediction_result.get("explanation", []) or []
    recommendations = prediction_result.get("recommendations", []) or []

    speed_class = prediction_result.get("speed_class", "unknown")

    if predicted_days <= 7:
        risk_level = "low"
        sales_outlook = "Высокая вероятность быстрой продажи."
        urgency = "low"
    elif predicted_days <= 21:
        risk_level = "medium"
        sales_outlook = "Продажа выглядит реалистичной, но есть пространство для ускорения."
        urgency = "medium"
    elif predicted_days <= 45:
        risk_level = "elevated"
        sales_outlook = "Есть риск затянутой продажи, объявление стоит доработать."
        urgency = "high"
    else:
        risk_level = "high"
        sales_outlook = "Высокий риск долгой продажи без изменений в объявлении или цене."
        urgency = "critical"

    price_signal = "neutral"
    joined_expl = " ".join(explanation).lower()
    if "значительно выше" in joined_expl or "выше типичного уровня" in joined_expl:
        price_signal = "overpriced"
    elif "ниже типичного уровня" in joined_expl:
        price_signal = "underpriced"

    action_plan = []
    if price_signal == "overpriced":
        action_plan.append("Проверить цену относительно сопоставимых объявлений.")
    if price_signal == "underpriced":
        action_plan.append("Проверить, не занижена ли цена относительно состояния товара.")
    action_plan.extend(recommendations[:3])

    if not action_plan:
        action_plan = [
            "Сохранить текущую стратегию публикации.",
            "Контролировать входящий спрос и отклики.",
        ]

    return {
        "risk_level": risk_level,
        "urgency": urgency,
        "sales_outlook": sales_outlook,
        "price_signal": price_signal,
        "action_plan": action_plan,
        "speed_class": speed_class,
    }
