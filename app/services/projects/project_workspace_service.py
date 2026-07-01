from io import BytesIO
import pandas as pd

from app.repositories.project_repository import ProjectRepository
from app.repositories.listing_repository import ListingRepository
from app.repositories.project_prediction_repository import ProjectPredictionRepository
from app.services.prediction.service import PredictionService


class ProjectWorkspaceService:
    def __init__(self):
        self.project_repo = ProjectRepository()
        self.listing_repo = ListingRepository()
        self.prediction_repo = ProjectPredictionRepository()
        self.prediction_service = PredictionService()

    def _workspace_summary(self, listings: list[dict], predictions: list[dict]) -> dict:
        speed_dist = {"fast": 0, "medium": 0, "slow": 0}
        for p in predictions:
            sc = (p.get("speed_class") or "unknown")
            if sc in speed_dist:
                speed_dist[sc] += 1

        avg_days = None
        vals = [float(p["predicted_days"]) for p in predictions if p.get("predicted_days") is not None]
        if vals:
            avg_days = round(sum(vals) / len(vals), 2)

        risk_share = None
        if predictions:
            risk_share = round(((speed_dist["slow"] + speed_dist["medium"]) / len(predictions)) * 100, 2)

        return {
            "listings_count": len(listings),
            "predictions_count": len(predictions),
            "average_predicted_days": avg_days,
            "speed_distribution": speed_dist,
            "risk_share_percent": risk_share,
        }

    async def get_project_workspace(
        self,
        project_id: int,
        speed_filter: str | None = None,
        sort_by: str | None = None,
    ) -> dict:
        projects = await self.project_repo.list_projects()
        project = next((p for p in projects if p.id == project_id), None)

        listings_raw = await self.listing_repo.list_by_project(project_id)
        listing_ids = [x.id for x in listings_raw]
        predictions_raw = await self.prediction_repo.list_by_listing_ids(listing_ids)

        listings = [
            {
                "id": x.id,
                "project_id": x.project_id,
                "title": x.title,
                "category_name": x.category_name,
                "parent_category_name": x.parent_category_name,
                "region": x.region,
                "city": x.city,
                "user_type": x.user_type,
                "price": x.price,
                "deal_probability": x.deal_probability,
                "created_at": str(x.created_at),
            }
            for x in listings_raw
        ]

        predictions = [
            {
                "id": p.id,
                "listing_id": p.listing_id,
                "request_type": p.request_type,
                "title": p.title,
                "price": p.price,
                "predicted_days": p.predicted_days,
                "speed_class": p.speed_class,
                "created_at": str(p.created_at),
            }
            for p in predictions_raw
        ]

        summary = self._workspace_summary(listings, predictions)

        if speed_filter and speed_filter in {"fast", "medium", "slow"}:
            predictions = [p for p in predictions if p.get("speed_class") == speed_filter]

        if sort_by == "predicted_days_asc":
            predictions = sorted(predictions, key=lambda x: (x.get("predicted_days") is None, x.get("predicted_days") or 0))
        elif sort_by == "predicted_days_desc":
            predictions = sorted(predictions, key=lambda x: (x.get("predicted_days") is None, -(x.get("predicted_days") or 0)))

        return {
            "status": "ok",
            "project": None if project is None else {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "created_at": str(project.created_at),
            },
            "listings": listings,
            "predictions": predictions,
            "summary": summary,
            "filters": {
                "speed_filter": speed_filter or "",
                "sort_by": sort_by or "",
            },
        }

    async def create_listing_for_project(
        self,
        project_id: int,
        title: str | None,
        category_name: str | None,
        parent_category_name: str | None,
        region: str | None,
        city: str | None,
        user_type: str | None,
        price: float | None,
        deal_probability: float | None,
    ) -> dict:
        row = await self.listing_repo.create_listing(
            project_id=project_id,
            title=title,
            category_name=category_name,
            parent_category_name=parent_category_name,
            region=region,
            city=city,
            user_type=user_type,
            price=price,
            deal_probability=deal_probability,
        )
        return {
            "status": "ok",
            "item": {
                "id": row.id,
                "project_id": row.project_id,
                "title": row.title,
                "price": row.price,
                "created_at": str(row.created_at),
            },
        }

    async def import_listings_csv(self, project_id: int, content: bytes) -> dict:
        df = pd.read_csv(BytesIO(content))
        created = 0
        for _, row in df.iterrows():
            await self.listing_repo.create_listing(
                project_id=project_id,
                title=row.get("title"),
                category_name=row.get("category_name"),
                parent_category_name=row.get("parent_category_name"),
                region=row.get("region"),
                city=row.get("city"),
                user_type=row.get("user_type"),
                price=float(row.get("price")) if pd.notna(row.get("price")) else None,
                deal_probability=float(row.get("deal_probability")) if pd.notna(row.get("deal_probability")) else 0.0,
            )
            created += 1
        return {"status": "ok", "rows_imported": created}

    async def run_prediction_for_listing(self, listing_id: int) -> dict:
        row = await self.listing_repo.get(listing_id)
        if row is None:
            raise ValueError("Listing not found")

        payload = {
            "title": row.title,
            "description": "",
            "price": row.price,
            "category_name": row.category_name,
            "parent_category_name": row.parent_category_name,
            "region": row.region,
            "city": row.city,
            "user_type": row.user_type,
            "item_seq_number": 0,
            "param_1": None,
            "param_2": None,
            "param_3": None,
            "image": None,
            "deal_probability": row.deal_probability or 0.0,
        }

        result = await self.prediction_service.predict(payload)

        saved = await self.prediction_repo.add_prediction_for_listing(
            listing_id=listing_id,
            request_type="project_listing",
            title=row.title,
            price=row.price,
            category_name=row.category_name,
            parent_category_name=row.parent_category_name,
            region=row.region,
            city=row.city,
            user_type=row.user_type,
            deal_probability=row.deal_probability or 0.0,
            predicted_days=result.get("predicted_days"),
            speed_class=result.get("speed_class"),
        )

        return {
            "status": "ok",
            "listing_id": listing_id,
            "prediction_id": saved.id,
            "result": result,
        }

    async def run_batch_prediction_for_project(self, project_id: int) -> dict:
        listings = await self.listing_repo.list_by_project(project_id)
        count = 0
        for row in listings:
            await self.run_prediction_for_listing(row.id)
            count += 1
        return {"status": "ok", "predictions_created": count}

    async def export_predictions_csv(self, project_id: int) -> bytes:
        workspace = await self.get_project_workspace(project_id=project_id)
        rows = workspace["predictions"]
        df = pd.DataFrame(rows)
        if df.empty:
            df = pd.DataFrame(columns=["id", "listing_id", "title", "price", "predicted_days", "speed_class", "created_at"])
        return df.to_csv(index=False).encode("utf-8")