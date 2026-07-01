def build_explanation(prepared_row: dict, predicted_days: float) -> dict:
    explanation = []
    recommendations = []

    ratio = float(prepared_row.get("price_to_category_median", 1.0) or 1.0)
    has_image = int(prepared_row.get("has_image", 0) or 0)
    title_len = int(prepared_row.get("title_len", 0) or 0)
    desc_len = int(prepared_row.get("description_len", 0) or 0)
    param_filled = int(prepared_row.get("param_filled_count", 0) or 0)
    deal_probability = float(prepared_row.get("deal_probability", 0.0) or 0.0)

    delta_pct = round((ratio - 1) * 100, 1)
    if ratio > 2.0:
        explanation.append("Цена значительно выше уровня по категории.")
        recommendations.append("Проверить, не завышена ли цена относительно сопоставимых объявлений.")
    elif ratio > 1.15:
        explanation.append(f"Цена выше типичного уровня по категории примерно на {delta_pct}%.")
        recommendations.append("Рассмотреть умеренное снижение цены относительно рынка.")
    elif ratio < 0.9:
        explanation.append(f"Цена ниже типичного уровня по категории примерно на {round((1 - ratio) * 100, 1)}%.")
    else:
        explanation.append("Цена близка к типичному уровню по категории.")

    if has_image:
        explanation.append("Наличие изображения положительно влияет на скорость продажи.")
    else:
        recommendations.append("Добавить качественные фотографии объявления.")

    if title_len < 15:
        recommendations.append("Сделать заголовок более информативным.")
    if desc_len < 60:
        recommendations.append("Расширить описание товара, состояния и комплектации.")
    if param_filled < 2:
        recommendations.append("Заполнить больше параметров объявления.")
    if deal_probability >= 0.6:
        explanation.append("Вероятность сделки находится на хорошем уровне.")
    elif deal_probability < 0.3:
        recommendations.append("Усилить привлекательность объявления: описание, фото и цену.")

    if predicted_days <= 7:
        speed_class = "fast"
    elif predicted_days <= 30:
        speed_class = "medium"
    else:
        speed_class = "slow"

    return {"speed_class": speed_class, "explanation": explanation, "recommendations": recommendations[:5]}
