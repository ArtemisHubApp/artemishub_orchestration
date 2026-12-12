"""Contrato do fragmento de implantação usado na janela de validação do Oráculo."""

import json
from pathlib import Path


def test_escala_e_sondas_dos_agents() -> None:
    arquivo = Path(__file__).resolve().parents[1] / "deploy" / "agents-validacao.json"
    modelo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert set(modelo) == {"app", "scale", "probes"}
    assert modelo["app"] == "artemis-agents"
    assert modelo["scale"] == {"minReplicas": 1}
    sondas = modelo["probes"]
    assert len(sondas) == 3
    por_tipo = {sonda["type"]: sonda for sonda in sondas}
    assert set(por_tipo) == {"Startup", "Readiness", "Liveness"}
    for sonda in sondas:
        assert sonda["httpGet"] == {"path": "/health", "port": 8011}
        assert 0 < sonda["timeoutSeconds"] <= sonda["periodSeconds"]
        assert sonda["failureThreshold"] >= 3

    inicio = por_tipo["Startup"]
    assert inicio["initialDelaySeconds"] == 5
    assert inicio["timeoutSeconds"] == 3
    assert (inicio["periodSeconds"], inicio["failureThreshold"]) == (3, 30)
    pronta, viva = por_tipo["Readiness"], por_tipo["Liveness"]
    assert (pronta["periodSeconds"], pronta["failureThreshold"]) == (5, 3)
    assert (viva["periodSeconds"], viva["failureThreshold"]) == (15, 4)
