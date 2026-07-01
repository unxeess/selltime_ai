from app.services.data_quality.validators import DataQualityService

if __name__ == "__main__":
    service = DataQualityService()
    print(service.validate())
