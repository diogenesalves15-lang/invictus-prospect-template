#!/usr/bin/env python3
"""Merge + dedup dos CSVs do extrator para prospeccao Pernambuco / Saude (Di Alves)."""
import csv, glob, os, re, sys, io
from pathlib import Path

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BASE = Path(__file__).parent
SRC = str(BASE / "prospects")
OUT_CSV = str(BASE / "leads_merged.csv")

pattern = os.path.join(SRC, "*.csv")
files = sorted([f for f in glob.glob(pattern) if "_agente" not in f])
print(f"Lendo {len(files)} CSVs:")
for f in files:
    print(f"  {os.path.basename(f)}")

all_rows = []
seen_phone = set()
seen_name = set()
dup_count = 0

for f in files:
    origem = re.sub(r"^\d{4}-\d{2}-\d{2}_", "", os.path.basename(f)).replace(".csv", "")
    with open(f, "r", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            phone = (row.get("whatsapp") or "").strip()
            name_key = (row.get("nome") or "").strip().lower()
            if phone and phone in seen_phone:
                dup_count += 1
                continue
            if name_key and name_key in seen_name:
                dup_count += 1
                continue
            if phone:
                seen_phone.add(phone)
            if name_key:
                seen_name.add(name_key)
            row["query_origem"] = origem
            all_rows.append(row)

print(f"\nTotal unicos: {len(all_rows)} (duplicados removidos: {dup_count})")

eh_celular = [r for r in all_rows if (r.get("celular") or "").strip().lower() == "sim"]
com_site = [r for r in all_rows if (r.get("site") or "").strip()]
cel_e_site = [r for r in all_rows
              if (r.get("celular") or "").strip().lower() == "sim" and (r.get("site") or "").strip()]
print(f"Celular (WhatsApp provavel): {len(eh_celular)}")
print(f"Com site: {len(com_site)}")
print(f"Celular E site: {len(cel_e_site)}")

BLACKLIST_TERMS = [
    "receita federal", "prefeitura", "governo",
    "imobiliaria", "imoveis", "imovel",
    "cartorio", "tabelionato",
    "escola", "colegio", "faculdade", "universidade",
    "pet shop", "oficina", "borracharia",
    "restaurante", "pizzaria", "lanchonete",
    "supermercado", "mercado", "padaria",
    "banco bradesco", "banco itau", "banco santander",
    "banco do brasil", "caixa economica",
    "farmacia", "drogaria",
    "laboratorio", "laboratório",
    "hospital universitario", "hospital geral", "upa ",
    "pronto socorro", "pronto-socorro",
    "secretaria", "ministerio",
]

NICHE_TERMS = [
    # odonto
    "odontol",      # odontologia, odontológica
    "dental",
    "dentist",      # dentista, dentistas
    "ortodont",     # ortodontia
    "implant",      # implantodontia
    "buco",         # buco-maxilo
    # médico / saúde
    "medic",        # médico, medicina, clínica médica
    "clinic",       # clínica
    "consultorio",  # consultório
    "consultório",
    "saude",        # saúde
    "saúde",
    "cardiolog",    # cardiologia
    "dermatolog",   # dermatologia
    "pediatr",      # pediatria
    "ginecolog",    # ginecologia
    "neurolog",     # neurologia
    "ortoped",      # ortopedia
    "oftalmolog",   # oftalmologia
    "psiquiatr",    # psiquiatria
    "endocrinolog", # endocrinologia
]

PE_DDDS = {"81", "87"}

PE_CIDADES = {
    "RECIFE", "OLINDA", "CARUARU", "PETROLINA",
    "JABOATAO", "JABOATÃO", "PAULISTA",
    "CAMARAGIBE", "GARANHUNS",
    "VITORIA DE SANTO ANTAO", "VITÓRIA DE SANTO ANTÃO",
    "CARPINA", "CABO DE SANTO AGOSTINHO",
    "SAO LOURENCO DA MATA", "SÃO LOURENÇO DA MATA",
    "ARCOVERDE", "SERRA TALHADA", "SALGUEIRO",
    "CAETES", "BELO JARDIM", "PESQUEIRA",
    "CARUARU", "PERNAMBUCO", "IPOJUCA",
    "NAZARE DA MATA", "NAZARÉ DA MATA",
    "TIMBAUBA", "TIMBAUBÁ",
    "LIMOEIRO", "SURUBIM", "BEZERROS",
    "GRAVATÁ", "GRAVATA", "CABROBO", "CABROBÓ",
}


def is_valid(row):
    nome = (row.get("nome") or "").lower()
    cat = (row.get("categoria") or "").lower()
    endereco = (row.get("endereco") or "").upper()
    telefone = row.get("telefone") or ""
    for term in BLACKLIST_TERMS:
        if term in nome:
            return False
    estado_ok = " PE" in endereco or "PERNAMBUCO" in endereco
    cidade_ok = any(c in endereco for c in PE_CIDADES)
    if not (estado_ok or cidade_ok):
        return False
    ddd_match = re.search(r"\((\d{2})\)", telefone)
    if ddd_match and ddd_match.group(1) not in PE_DDDS:
        return False
    combined = nome + " " + cat
    return any(t in combined for t in NICHE_TERMS)


candidatos = [
    r for r in all_rows
    if (r.get("celular") or "").strip().lower() == "sim" or (r.get("site") or "").strip()
]
filtrados = [r for r in candidatos if is_valid(r)]
print(f"Apos filtro de nicho: {len(filtrados)}")


def rank_key(row):
    try: score = float(row.get("score") or 0)
    except: score = 0
    try: nrl = float(row.get("nrl") or 10)
    except: nrl = 10
    try: avals = int(row.get("avaliacoes") or 0)
    except: avals = 0
    return (-score, nrl, -avals)


filtrados.sort(key=rank_key)

TOP_N = 100
selecionados = filtrados[:TOP_N]

if selecionados:
    fieldnames = list(selecionados[0].keys())
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(selecionados)
    print(f"\nCSV merged salvo: {OUT_CSV}")
    print(f"Selecionados (top {len(selecionados)} de {len(filtrados)}):")
    for i, r in enumerate(selecionados[:60], 1):
        print(f"  {i:2d}. {(r['nome'])[:55]:55s} | score {r.get('score'):>3} | {r.get('whatsapp')}")
else:
    print("\nNenhum lead passou o filtro.")
    print("Verifique NICHE_TERMS, BLACKLIST_TERMS e a filtragem de estado.")
