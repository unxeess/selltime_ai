from __future__ import annotations
import io
from typing import Any
import pandas as pd
from app.core.exceptions import ValidationError


class InputValidator:
    REQUIRED_BATCH_COLUMNS = ["title", "price", "category_name", "parent_category_name", "region", "city", "user_type"]

    def validate_listing_payload(self, payload: dict[str, Any]) -> None:
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ValidationError("Нужно заполнить заголовок объявления.", field="title")

        try:
            price_value = float(payload.get("price"))
        except (TypeError, ValueError):
            raise ValidationError("Цена должна быть числом.", field="price")

        if price_value < 0:
            raise ValidationError("Цена не может быть отрицательной.", field="price")
        if price_value > 1_000_000_000:
            raise ValidationError("Цена выглядит нереалистично большой.", field="price")

        for field, label in [
            ("category_name", "категорию"),
            ("parent_category_name", "родительскую категорию"),
            ("region", "регион"),
            ("city", "город"),
            ("user_type", "тип продавца")
        ]:
            if not str(payload.get(field) or "").strip():
                raise ValidationError(f"Нужно выбрать {label}.", field=field)

        try:
            seq = float(payload.get("item_seq_number", 0))
        except (TypeError, ValueError):
            raise ValidationError("Порядковый номер должен быть числом.", field="item_seq_number")

        if seq < 0:
            raise ValidationError("Порядковый номер не может быть отрицательным.", field="item_seq_number")

    def validate_scenario_prices(self, prices: list[float]) -> None:
        if not prices:
            raise ValidationError("Нужно указать хотя бы одну сценарную цену.", field="scenario_prices")
        if len(prices) > 20:
            raise ValidationError("Слишком много сценарных цен. Укажи не более 20 значений.", field="scenario_prices")
        for price in prices:
            if price < 0:
                raise ValidationError("Сценарная цена не может быть отрицательной.", field="scenario_prices")

    def validate_batch_csv_bytes(self, content: bytes) -> pd.DataFrame:
        if not content:
            raise ValidationError("Загруженный файл пустой.", field="file")

        try:
            df = pd.read_csv(io.BytesIO(content))
        except pd.errors.EmptyDataError:
            raise ValidationError("CSV-файл пустой или не содержит колонок.", field="file")
        except Exception as exc:
            raise ValidationError(f"Не удалось прочитать CSV-файл: {exc}", field="file")

        if df.empty:
            raise ValidationError("CSV-файл не содержит строк с объявлениями.", field="file")

        missing = [col for col in self.REQUIRED_BATCH_COLUMNS if col not in df.columns]
        if missing:
            raise ValidationError(
                f"В CSV не хватает обязательных колонок: {', '.join(missing)}",
                field="file"
            )

        if len(df) > 10000:
            raise ValidationError("Для одной batch-загрузки разрешено не более 10000 строк.", field="file")

        if pd.to_numeric(df["price"], errors="coerce").isna().all():
            raise ValidationError("В колонке price нет корректных числовых значений.", field="price")

        return df