"""Parâmetros experimentais da Etapa 1. Não são limites legais ou validados."""
from dataclasses import dataclass, field
from math import isfinite

@dataclass(frozen=True)
class MotorConfig:
    coef_inclinacao: float = 0.5
    raio_minimo_m: dict[int, float] = field(default_factory=lambda: {5: 12.5, 6: 15.0})
    velocidade_estimada_kmh: dict[str, float] = field(default_factory=lambda: {
        "service": 20, "residential": 30, "tertiary": 40,
        "secondary": 50, "primary": 60, "trunk": 80, "motorway": 80,
    })
    cache_fresco_min: int = 10
    cache_valido_min: int = 30
    fator_nevoeiro: float = 0.7
    penalidade_segunda_passada: float = 50.0

    def __post_init__(self):
        if not isfinite(self.coef_inclinacao) or self.coef_inclinacao < 0:
            raise ValueError("Coeficiente inválido")
        if set(self.raio_minimo_m) != {5, 6} or any(not isfinite(v) or v <= 0 for v in self.raio_minimo_m.values()):
            raise ValueError("Raios de teste inválidos")
        if any(not isfinite(v) or v <= 0 for v in self.velocidade_estimada_kmh.values()):
            raise ValueError("Velocidades estimadas inválidas")
        if not 0 < self.cache_fresco_min <= self.cache_valido_min:
            raise ValueError("Cache inválido")
        # Regras oficiais não flexibilizadas por configuração.
        if self.fator_nevoeiro != 0.7 or self.penalidade_segunda_passada != 50:
            raise ValueError("RN02/RN08: fatores fixos")
