from dataclasses import dataclass, field


@dataclass
class PredictionResult:
    predicted_days: float
    explanation: list[str] = field(default_factory=list)
