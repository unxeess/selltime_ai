def generate_recommendations(payload: dict, predicted_days: float) -> list[str]:
    recommendations: list[str] = []

    price = payload.get("price")
    if price is not None and price > 150000:
        recommendations.append("Высокая цена может заметно замедлять продажу. Стоит проверить рыночную цену аналога.")

    description = (payload.get("description") or "").strip()
    if len(description) < 80:
        recommendations.append("Описание выглядит коротким. Более подробное описание обычно повышает ликвидность объявления.")

    title = (payload.get("title") or "").strip()
    if len(title) < 12:
        recommendations.append("Слишком короткий заголовок ухудшает восприятие объявления. Лучше добавить модель, состояние и ключевые характеристики.")

    has_image = payload.get("has_image")
    if has_image in (0, None):
        recommendations.append("Добавление качественных фото может ускорить продажу.")

    deal_probability = payload.get("deal_probability")
    if deal_probability is not None and deal_probability < 0.35:
        recommendations.append("Низкая вероятность сделки указывает на слабую ликвидность. Стоит улучшить цену, фото и описание.")

    if predicted_days > 45:
        recommendations.append("Ожидается длинный цикл продажи. Стоит подготовить альтернативные ценовые сценарии.")
    elif predicted_days < 10:
        recommendations.append("Объявление выглядит достаточно ликвидным и должно продаться относительно быстро.")

    return recommendations[:5]
