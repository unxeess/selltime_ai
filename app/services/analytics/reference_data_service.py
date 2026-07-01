from app.data.reference_data import (
    REGIONS, CITIES_BY_REGION, ALL_CITIES,
    PARENT_CATEGORIES, CHILDREN_CATEGORIES_BY_PARENT
)


class ReferenceDataService:
    def __init__(self):
        self._cache = None

    def get_reference_data(self) -> dict:
        if self._cache is not None:
            return self._cache

        result = {
            "regions": REGIONS,
            "cities": ALL_CITIES,
            "city_map": CITIES_BY_REGION,
            "parent_categories": PARENT_CATEGORIES,
            "categories": self._get_all_categories(),
            "category_map": CHILDREN_CATEGORIES_BY_PARENT,
            "user_types": ["Частное лицо", "Агентство", "Магазин", "Производитель", "Посредник", "Комиссионный магазин"],
        }

        self._cache = result
        return result

    def _get_all_categories(self) -> list:
        all_categories = []
        for categories in CHILDREN_CATEGORIES_BY_PARENT.values():
            all_categories.extend(categories)
        return sorted(set(all_categories))

    def clear_cache(self):
        self._cache = None