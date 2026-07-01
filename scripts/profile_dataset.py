from app.services.analytics.dataset_profile import DatasetProfileService

if __name__ == "__main__":
    service = DatasetProfileService()
    print(service.build_profile())
