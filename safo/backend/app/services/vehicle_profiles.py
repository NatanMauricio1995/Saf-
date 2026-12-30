"""RN05/RN06. Dimensões fixas experimentais; não inferem veículo real."""
from dataclasses import dataclass
from enum import StrEnum

class Uso(StrEnum):
    MOTO = "motorcycle"
    CARRO = "motorcar"
    MERCADORIAS = "goods"
    CAMINHAO = "hgv"
    ONIBUS = "bus"

@dataclass(frozen=True)
class PerfilVeiculo:
    id: int
    nome_pt: str
    nome_en: str
    largura_m: float
    altura_m: float
    comprimento_m: float
    peso_t: float
    rampa_subida_max_pct: float
    rampa_descida_max_pct: float
    penalidade_molhado: float
    penalidade_sem_asfalto: float
    usos: frozenset[Uso]

F = frozenset
I = float("inf")
PERFIS = {
  1: PerfilVeiculo(1,"Motocicleta","Motorcycle",.9,1.5,2.2,.3,22,20,1.5,.3,F({Uso.MOTO})),
  2: PerfilVeiculo(2,"Carro de passeio","Passenger car",2,1.8,4.5,2,18,18,.2,.6,F({Uso.CARRO})),
  3: PerfilVeiculo(3,"4x4","4x4",2.1,2.1,4.8,3,25,22,0,.1,F({Uso.CARRO})),
  4: PerfilVeiculo(4,"Utilitário / Van","Utility vehicle / Van",2.3,2.6,6,3.5,15,14,.4,1.2,F({Uso.CARRO,Uso.MERCADORIAS})),
  5: PerfilVeiculo(5,"Caminhão rígido / Ônibus urbano","Rigid truck / City bus",2.6,3.6,12,16,11,10,1,I,F({Uso.CAMINHAO,Uso.ONIBUS})),
  6: PerfilVeiculo(6,"Ônibus de viagem / Carreta","Coach / Articulated truck",2.6,4.2,18.6,45,8,7,I,I,F({Uso.CAMINHAO,Uso.ONIBUS})),
}

@dataclass(frozen=True)
class Veiculo:
    categoria: int
    carregado: bool = False
    uso: Uso | None = None

    def __post_init__(self):
        if self.categoria not in PERFIS:
            raise ValueError("Categoria inválida")
        if self.uso is not None and self.uso not in self.perfil.usos:
            raise ValueError("Uso incompatível com a categoria")

    @property
    def perfil(self) -> PerfilVeiculo:
        return PERFIS[self.categoria]

    @property
    def usos(self) -> frozenset[Uso]:
        # Sem subtipo, o motor respeita a união conservadora das restrições.
        return F({self.uso}) if self.uso is not None else self.perfil.usos

    @property
    def limites_rampa(self) -> tuple[float, float]:
        f = .75 if self.carregado else 1.
        return self.perfil.rampa_subida_max_pct*f, self.perfil.rampa_descida_max_pct*f
