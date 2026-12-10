"""Generates a fictional but realistic fixed-asset inventory (Brazilian context).

Everything is seeded, so the same seed always produces the same inventory.
"""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from asset_mcp.depreciation import USEFUL_LIFE_YEARS

REF_DATE = date(2026, 11, 27)

# (description, min value, max value) in R$
CATALOG: dict[str, list[tuple[str, int, int]]] = {
    "Informática": [
        ("Notebook Dell Latitude", 3800, 7900),
        ("Desktop Lenovo ThinkCentre", 2900, 5200),
        ("Monitor 24 polegadas", 700, 1500),
        ("Impressora multifuncional laser", 1800, 6500),
        ("Servidor rack", 18000, 45000),
        ("Switch gerenciável 24 portas", 2500, 7000),
        ("Nobreak 3 kVA", 2200, 4800),
    ],
    "Mobiliário": [
        ("Mesa de escritório em L", 900, 2400),
        ("Cadeira ergonômica", 650, 2100),
        ("Armário de aço 2 portas", 800, 1700),
        ("Arquivo de aço 4 gavetas", 700, 1400),
        ("Mesa de reunião 8 lugares", 2200, 5500),
        ("Estante de aço", 350, 900),
    ],
    "Veículos": [
        ("Fiat Strada", 85000, 125000),
        ("Volkswagen Saveiro", 80000, 110000),
        ("Toyota Hilux", 210000, 320000),
        ("Fiat Fiorino", 90000, 120000),
        ("Motocicleta Honda CG 160", 14000, 19000),
    ],
    "Máquinas e Equipamentos": [
        ("Empilhadeira elétrica", 75000, 160000),
        ("Compressor de ar", 4500, 18000),
        ("Gerador a diesel", 28000, 95000),
        ("Paleteira hidráulica", 1800, 4200),
        ("Furadeira de bancada", 1500, 4800),
    ],
    "Eletrodomésticos": [
        ("Ar-condicionado split 12.000 BTU", 2200, 3800),
        ("Geladeira duplex", 2500, 4500),
        ("Bebedouro industrial", 900, 2200),
        ("Micro-ondas", 450, 900),
        ("Cafeteira industrial", 800, 2500),
    ],
    "Instalações": [
        ("Câmera de segurança IP", 450, 1300),
        ("Central de alarme", 1200, 3500),
        ("Divisória de escritório", 3000, 9000),
        ("Catraca de controle de acesso", 4500, 9500),
    ],
    "Telefonia": [
        ("Smartphone corporativo", 1500, 4200),
        ("Telefone IP", 350, 900),
        ("Central telefônica PABX", 3500, 12000),
        ("Rádio comunicador", 600, 1600),
    ],
}

CATEGORY_WEIGHTS = {
    "Informática": 0.32, "Mobiliário": 0.27, "Veículos": 0.04,
    "Máquinas e Equipamentos": 0.08, "Eletrodomésticos": 0.12,
    "Instalações": 0.07, "Telefonia": 0.10,
}

SECTORS = [
    "Administrativo", "Financeiro", "Recursos Humanos", "Tecnologia da Informação",
    "Jurídico", "Compras", "Almoxarifado", "Manutenção", "Logística",
    "Produção", "Comercial", "Diretoria",
]

# (unit, city, state, weight) - headquarters in Lucélia/SP
UNITS = [
    ("Matriz", "Lucélia", "SP", 0.34),
    ("Filial Adamantina", "Adamantina", "SP", 0.12),
    ("Filial Presidente Prudente", "Presidente Prudente", "SP", 0.14),
    ("Filial Marília", "Marília", "SP", 0.10),
    ("Filial Londrina", "Londrina", "PR", 0.10),
    ("Filial Campo Grande", "Campo Grande", "MS", 0.08),
    ("Filial Uberlândia", "Uberlândia", "MG", 0.07),
    ("Escritório Rio de Janeiro", "Rio de Janeiro", "RJ", 0.05),
]

WRITE_OFF_REASONS = ["Obsolescência", "Quebra irreparável", "Extravio", "Doação", "Venda"]
WRITE_OFF_WEIGHTS = [0.42, 0.28, 0.06, 0.10, 0.14]

CONDITIONS = ["Novo", "Bom", "Regular", "Ruim", "Inservível"]


def _condition(rng: np.random.Generator, life_used: float) -> str:
    """Older assets (relative to useful life) tend to be in worse condition."""
    if life_used < 0.15:
        weights = [0.75, 0.25, 0, 0, 0]
    elif life_used < 0.6:
        weights = [0.05, 0.65, 0.25, 0.05, 0]
    elif life_used < 1.0:
        weights = [0, 0.35, 0.45, 0.17, 0.03]
    else:
        weights = [0, 0.15, 0.40, 0.33, 0.12]
    return str(rng.choice(CONDITIONS, p=weights))


def generate_inventory(n: int = 1500, seed: int = 42, ref: date = REF_DATE) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    categories = list(CATEGORY_WEIGHTS)
    unit_weights = np.array([u[3] for u in UNITS])
    start = date(2012, 1, 1).toordinal()
    span = ref.toordinal() - start

    rows = []
    for i in range(n):
        category = str(rng.choice(categories, p=list(CATEGORY_WEIGHTS.values())))
        desc, lo, hi = CATALOG[category][rng.integers(len(CATALOG[category]))]
        unit = UNITS[rng.choice(len(UNITS), p=unit_weights)]
        # skew acquisitions toward recent years
        acquired = date.fromordinal(start + int(span * rng.beta(2.2, 1.3)))
        cost = round(float(rng.uniform(lo, hi)), 2)
        life = USEFUL_LIFE_YEARS[category]
        age_years = (ref - acquired).days / 365.25
        life_used = age_years / life

        status, write_off, reason = "Ativo", None, None
        p_write_off = min(0.85, 0.02 + 0.45 * max(life_used - 0.5, 0))
        if rng.random() < p_write_off:
            status = "Baixado"
            reason = str(rng.choice(WRITE_OFF_REASONS, p=WRITE_OFF_WEIGHTS))
            days_after = int(rng.uniform(0.3, 1.0) * (ref - acquired).days)
            write_off = acquired + timedelta(days=max(days_after, 1))
            if write_off > ref:
                write_off = ref
        elif rng.random() < 0.04:
            status = "Em manutenção"

        rows.append({
            "plaqueta": f"{i + 1:06d}",
            "descricao": desc,
            "categoria": category,
            "setor": str(rng.choice(SECTORS)),
            "unidade": unit[0],
            "cidade": unit[1],
            "uf": unit[2],
            "data_aquisicao": acquired,
            "valor_aquisicao": cost,
            "estado_conservacao": _condition(rng, life_used),
            "status": status,
            "data_baixa": write_off,
            "motivo_baixa": reason,
        })
    return pd.DataFrame(rows)


def write_db(df: pd.DataFrame, path: Path) -> None:
    """Writes the inventory to SQLite: an `ativos` table plus lookup tables."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    out = df.copy()
    for col in ("data_aquisicao", "data_baixa"):
        out[col] = out[col].map(lambda d: d.isoformat() if d is not None and not pd.isna(d) else None)
    with sqlite3.connect(path) as con:
        out.to_sql("ativos", con, index=False)
        pd.DataFrame({"setor": sorted(df["setor"].unique())}).to_sql("setores", con, index=False)
        pd.DataFrame({
            "categoria": list(USEFUL_LIFE_YEARS),
            "vida_util_anos": list(USEFUL_LIFE_YEARS.values()),
        }).to_sql("categorias", con, index=False)
