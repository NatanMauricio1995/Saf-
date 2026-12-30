from datetime import datetime,timedelta,timezone
import pytest
from app.services.weather_service import *
from app.services.station_selection import Estacao,estacao_mais_proxima
from app.models.schemas import NoViario

@pytest.mark.parametrize("indicador,limites",[(0,(2.5,10,25)),(1,(30,60,100)),(2,(80,120,180)),(3,(5,15,30))])
@pytest.mark.parametrize("indice",[0,1,2])
@pytest.mark.parametrize("offset",[-.001,0,.001])
def test_limites_exatos_CT03(indicador,limites,indice,offset):
    valores=[0.]*4
    valores[indicador]=limites[indice]+offset
    assert nivel_pluviometrico(*valores)==(indice if offset<0 else indice+1)

def test_maior_nivel():
    assert nivel_pluviometrico(0,0,180,0)==Nivel.FORTE
    assert nivel_pluviometrico(10,30,80,15)==Nivel.MEDIA

@pytest.mark.parametrize("wmo,vis,esperado",[(45,1000,True),(48,1000,True),(0,499.9,True),
    (0,500,False),(0,1000,False),(None,None,None),(0,None,None),(None,200,True)])
def test_nevoeiro_CT04(wmo,vis,esperado):
    assert detectar_nevoeiro(wmo,vis) is esperado

@pytest.mark.parametrize("v",[-1,float("nan"),float("inf"),None])
def test_dados_invalidos_nao_classificam(v):
    with pytest.raises(ValueError): nivel_observado(v,0,0)

T=datetime(2026,12,30,12,tzinfo=timezone.utc)
R="TESTE"
def _cache(nivel_cem=Nivel.FORTE,nivel_met=Nivel.FIRME):
    c=CacheClima()
    c.registrar(R,Leitura(Fonte.CEMADEN,T,nivel_cem),T)
    c.registrar(R,Leitura(Fonte.OPEN_METEO,T,nivel_met,True),T)
    return c

def test_CT07_nivel_3_nao_cai_depois_de_vencer_cache():
    c=_cache()
    c.marcar_falha(R,Fonte.CEMADEN)
    depois=T+timedelta(hours=4)
    c.registrar(R,Leitura(Fonte.OPEN_METEO,depois,Nivel.FIRME,False),depois)
    cond=c.resolver(R,depois)
    assert cond.nivel==Nivel.FORTE
    assert cond.frescor[0].idade_min==240
    assert cond.frescor[0].estado=="vencido"
    assert cond.contingencia
    assert ContextoClima.automatico(c,{R},depois).modo==Modo.AUTOMATICO

def test_CT07_previsao_retida_se_falha_so_open_meteo():
    c=_cache(Nivel.FIRME,Nivel.FORTE)
    c.marcar_falha(R,Fonte.OPEN_METEO)
    depois=T+timedelta(minutes=31)
    c.registrar(R,Leitura(Fonte.CEMADEN,depois,Nivel.FIRME),depois)
    cond=c.resolver(R,depois)
    assert cond.nivel==Nivel.FORTE
    assert cond.nevoeiro is True and cond.nevoeiro_desatualizado
    assert cond.frescor[1].idade_min==31

def test_recuperacao_exige_leitura_nova_da_fonte_que_falhou():
    c=_cache()
    c.marcar_falha(R,Fonte.CEMADEN)
    depois=T+timedelta(minutes=60)
    c.registrar(R,Leitura(Fonte.OPEN_METEO,depois,Nivel.FIRME,False),depois)
    assert not c.registrar(R,Leitura(Fonte.CEMADEN,T,Nivel.FIRME),depois)
    assert not c.registrar(R,Leitura(Fonte.CEMADEN,T+timedelta(minutes=1),Nivel.FIRME),depois)
    assert c.resolver(R,depois).nivel==Nivel.FORTE
    assert c.registrar(R,Leitura(Fonte.CEMADEN,depois,Nivel.FIRME),depois)
    assert c.resolver(R,depois).nivel==Nivel.FIRME
    assert not c.resolver(R,depois).contingencia

def test_cache_separado_e_fonte_firme_falhou_elevar_minimo_um():
    c=_cache(Nivel.FIRME,Nivel.FIRME)
    c.marcar_falha(R,Fonte.CEMADEN)
    assert c.resolver(R,T).nivel==Nivel.FRACA
    assert c.resolver("outra",T).nivel==Nivel.FRACA
    assert c.resolver("outra",T).nevoeiro is None
    assert c.resolver("outra",T).frescor[0].idade_min is None

@pytest.mark.parametrize("minutos,estado",[(0,"fresco"),(10,"fresco"),(10.01,"cache"),(30,"cache"),(30.01,"vencido")])
def test_idade_e_limites_cache(minutos,estado):
    c=_cache()
    cond=c.resolver(R,T+timedelta(minutes=minutos))
    assert cond.frescor[0].estado==estado
    assert cond.frescor[0].idade_min==pytest.approx(minutos)
    assert cond.nivel==3

def test_nova_previsao_sem_nevoeiro_nao_apaga_alerta_anterior():
    c=_cache()
    depois=T+timedelta(minutes=5)
    c.registrar(R,Leitura(Fonte.OPEN_METEO,depois,Nivel.FIRME,None),depois)
    cond=c.resolver(R,depois)
    assert cond.nevoeiro is True and cond.nevoeiro_desatualizado
    assert cond.frescor[1].nevoeiro_idade_min==5

def test_leitura_futura_rejeitada():
    c=CacheClima()
    with pytest.raises(ValueError): c.registrar(R,Leitura(Fonte.CEMADEN,T+timedelta(minutes=1),Nivel.FORTE),T)

def test_estacao_validada_proxima_deterministica():
    z=NoViario("z",0,0)
    perto=Estacao("perto",NoViario("p",0,.001))
    longe=Estacao("longe",NoViario("l",0,.01))
    nao_validada=Estacao("invalida",z,False)
    assert estacao_mais_proxima(z,(longe,perto,nao_validada))==perto
    assert estacao_mais_proxima(z,(longe,perto),10) is None

def test_automatico_sem_regiao_nao_vira_simples():
    ctx=ContextoClima.automatico(CacheClima(),set(),T)
    assert ctx.condicao("desconhecida").nivel==Nivel.FRACA
    assert ctx.condicao("desconhecida").contingencia

def test_snapshot_clima_nao_muda_apos_nova_leitura():
    c=_cache()
    ctx=ContextoClima.automatico(c,{R},T)
    depois=T+timedelta(minutes=1)
    c.registrar(R,Leitura(Fonte.CEMADEN,depois,Nivel.FIRME),depois)
    assert ctx.condicao(R).nivel==Nivel.FORTE
    with pytest.raises(TypeError): ctx.por_regiao[R]=Condicao(Nivel.FIRME,False)

def test_leitura_parcial_invalida_nao_baixa_nivel():
    c=_cache()
    depois=T+timedelta(minutes=5)
    assert not c.atualizar_cemaden(R,depois,depois,0,0,None)
    cond=c.resolver(R,depois)
    assert cond.nivel==Nivel.FORTE and cond.frescor[0].falhou
    assert cond.frescor[0].idade_min==5

def test_previsao_antiga_nao_apaga_nevoeiro_e_nivel_retido():
    c=_cache(Nivel.FIRME,Nivel.FORTE)
    depois=T+timedelta(hours=4)
    assert not c.registrar(R,Leitura(Fonte.OPEN_METEO,T+timedelta(minutes=10),Nivel.FIRME,False),depois)
    assert c.resolver(R,depois).nevoeiro is True
    assert c.resolver(R,depois).nivel==Nivel.FORTE
    assert c.registrar(R,Leitura(Fonte.OPEN_METEO,T+timedelta(minutes=20),Nivel.FORTE,False),depois)
    assert c.resolver(R,depois).nevoeiro is True

def test_checkpoint_ambiental_reinicio_nao_baixa_alerta_ou_rejuvenesce():
    import json
    c=_cache()
    c.marcar_falha(R,Fonte.CEMADEN)
    depois=T+timedelta(hours=6)
    c.registrar(R,Leitura(Fonte.OPEN_METEO,depois,Nivel.FIRME,False),depois)
    checkpoint=json.loads(json.dumps(c.exportar_estado()))
    restaurado=CacheClima.restaurar_estado(checkpoint,depois)
    cond=restaurado.resolver(R,depois)
    assert cond.nivel==Nivel.FORTE and cond.frescor[0].falhou
    assert cond.frescor[0].idade_min==360
    assert restaurado.exportar_estado()==checkpoint
    novo=depois+timedelta(minutes=1)
    restaurado.registrar(R,Leitura(Fonte.CEMADEN,novo,Nivel.FIRME),novo)
    assert restaurado.resolver(R,novo).nivel==Nivel.FIRME

def test_checkpoint_invalido_nao_restaura():
    with pytest.raises(ValueError): CacheClima.restaurar_estado({"versao":0},T)
    c=_cache()
    with pytest.raises(ValueError): CacheClima.restaurar_estado(c.exportar_estado(),T-timedelta(minutes=1))
