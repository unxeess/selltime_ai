class ListingQualityService:
    def evaluate(self, payload: dict) -> dict:
        title = str(payload.get("title") or "").strip()
        description = str(payload.get("description") or "").strip()
        price = float(payload.get("price") or 0)
        category_name = str(payload.get("category_name") or "").strip()
        parent_category_name = str(payload.get("parent_category_name") or "").strip()
        region = str(payload.get("region") or "").strip()
        city = str(payload.get("city") or "").strip()
        user_type = str(payload.get("user_type") or "").strip()
        image = str(payload.get("image") or "").strip()

        param_1 = str(payload.get("param_1") or "").strip()
        param_2 = str(payload.get("param_2") or "").strip()
        param_3 = str(payload.get("param_3") or "").strip()
        params = [param_1, param_2, param_3]

        score = 0
        issues = []
        strengths = []
        recommendations = []
        publication_ready = True

        title_words = len(title.split())
        description_words = len(description.split())
        filled_params = sum(1 for x in params if x)

        if len(title) >= 12 and title_words >= 2:
            score += 18
            strengths.append("Заголовок выглядит содержательным.")
        else:
            publication_ready = False
            issues.append("Заголовок слишком короткий или слишком общий.")
            recommendations.append("Добавьте в заголовок бренд, модель и состояние.")

        if len(description) >= 80 and description_words >= 8:
            score += 20
            strengths.append("Описание достаточно подробное.")
        else:
            publication_ready = False
            issues.append("Описание слишком слабое.")
            recommendations.append("Опишите состояние, комплект, дефекты, условия передачи и использования.")

        if price > 0:
            score += 14
            strengths.append("Цена указана.")
        else:
            publication_ready = False
            issues.append("Цена не указана.")
            recommendations.append("Укажите цену.")

        if filled_params >= 2:
            score += 14
            strengths.append("Характеристики заполнены.")
        else:
            issues.append("Характеристик недостаточно.")
            recommendations.append("Заполните минимум 2 характеристики объявления.")

        if image:
            score += 10
            strengths.append("Есть изображение.")
        else:
            issues.append("Нет изображения.")
            recommendations.append("Добавьте фото товара для повышения доверия и качества карточки.")

        if all([category_name, parent_category_name, region, city, user_type]):
            score += 14
            strengths.append("Основные поля категории и локации заполнены.")
        else:
            publication_ready = False
            issues.append("Не заполнены все базовые классификационные поля.")
            recommendations.append("Заполните категорию, родительскую категорию, регион, город и тип продавца.")

        if len(title) > 70:
            issues.append("Заголовок слишком длинный.")
            recommendations.append("Сделайте заголовок короче и конкретнее.")
        else:
            score += 5

        if description_words >= 20:
            score += 5
            strengths.append("Описание хорошо раскрывает детали.")
        else:
            issues.append("Описание можно дополнить деталями.")
            recommendations.append("Добавьте больше фактов о состоянии и особенностях товара.")

        quality_class = "low"
        if score >= 80:
            quality_class = "high"
        elif score >= 50:
            quality_class = "medium"

        return {
            "score": int(score),
            "quality_class": quality_class,
            "issues": issues[:6],
            "strengths": strengths[:6],
            "recommendations": recommendations[:6],
            "publication_ready": publication_ready,
        }