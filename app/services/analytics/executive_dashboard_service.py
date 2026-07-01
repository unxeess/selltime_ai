from collections import Counter, defaultdict

from app.repositories.prediction_repository import PredictionRepository


class ExecutiveDashboardService:
    def __init__(self):
        self.repo = PredictionRepository()

    def build_dashboard(self, limit: int = 1000) -> dict:
        rows = self.repo.list_recent(limit=limit)

        items = []
        for r in rows:
            items.append({
                "id": r.id,
                "listing_id": r.listing_id,
                "title": r.title,
                "price": r.price,
                "category_name": r.category_name,
                "predicted_days": r.predicted_days,
                "speed_class": r.speed_class,
                "created_at": str(r.created_at),
            })

        total = len(items)
        fast = sum(1 for x in items if x["speed_class"] == "fast")
        medium = sum(1 for x in items if x["speed_class"] == "medium")
        slow = sum(1 for x in items if x["speed_class"] == "slow")

        avg_days = None
        vals = [float(x["predicted_days"]) for x in items if x.get("predicted_days") is not None]
        if vals:
            avg_days = round(sum(vals) / len(vals), 2)

        risk_percent = None
        if total > 0:
            risk_percent = round(((medium + slow) / total) * 100, 2)

        cat_counter = Counter()
        cat_risk = defaultdict(lambda: {"total": 0, "risky": 0})
        for x in items:
            cat = x.get("category_name") or "Не указано"
            cat_counter[cat] += 1
            cat_risk[cat]["total"] += 1
            if x.get("speed_class") in {"medium", "slow"}:
                cat_risk[cat]["risky"] += 1

        top_categories = [{"category": k, "count": v} for k, v in cat_counter.most_common(10)]

        risky_categories = []
        for cat, stat in cat_risk.items():
            if stat["total"] == 0:
                continue
            risky_categories.append({
                "category": cat,
                "total": stat["total"],
                "risky": stat["risky"],
                "risk_percent": round((stat["risky"] / stat["total"]) * 100, 2),
            })
        risky_categories = sorted(risky_categories, key=lambda x: (x["risk_percent"], x["risky"]), reverse=True)[:10]

        problem_listings = [
            x for x in items if x.get("speed_class") in {"medium", "slow"}
        ]
        problem_listings = sorted(problem_listings, key=lambda x: (x.get("predicted_days") or 0), reverse=True)[:50]

        return {
            "status": "ok",
            "summary": {
                "total_predictions": total,
                "fast_count": fast,
                "medium_count": medium,
                "slow_count": slow,
                "average_predicted_days": avg_days,
                "risk_percent": risk_percent,
            },
            "top_categories": top_categories,
            "risky_categories": risky_categories,
            "problem_listings": problem_listings,
        }