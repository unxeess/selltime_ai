from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from functools import wraps
import time
from typing import Callable

predictions_total = Counter(
    'predictions_total',
    'Total number of predictions',
    ['speed_class', 'status']
)

prediction_duration = Histogram(
    'prediction_duration_seconds',
    'Prediction duration in seconds',
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

training_duration = Histogram(
    'training_duration_seconds',
    'Training duration in seconds',
    buckets=[60, 300, 600, 1800, 3600, 7200]
)

model_ready = Gauge(
    'model_ready',
    'Is model ready (1) or not (0)'
)

predictions_active = Gauge(
    'predictions_active',
    'Number of active predictions'
)

database_connections = Gauge(
    'database_connections',
    'Number of active database connections'
)

http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'path', 'status_code']
)

http_request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'path'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

cache_hit_rate = Gauge(
    'cache_hit_rate',
    'Cache hit rate',
    ['cache_name']
)

def track_prediction(speed_class: str, status: str):
    predictions_total.labels(speed_class=speed_class, status=status).inc()

def track_time(metric: Histogram):
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = func(*args, **kwargs)
                metric.observe(time.time() - start)
                return result
            except Exception:
                metric.observe(time.time() - start)
                raise
        return wrapper
    return decorator

def get_metrics():
    return generate_latest()

def get_metrics_headers():
    return {'Content-Type': CONTENT_TYPE_LATEST}