#!/usr/bin/env python3
"""
Gera lotes_v2 para Fase 05 (rapport humano real via subagentes IA).
Merge: base CSV + CNPJ da Fase A + dados BrasilAPI da Fase B.
"""
import csv, json, os, sys, io
from pathlib import Path

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BASE = Path(__file__).parent
CSV_IN = str(BASE / "leads_merged.csv")
CNPJ_JSON = str(BASE / "cnpj_enriquecidos.json")
OUT_DIR = BASE / "lotes_v2"
OUT_DIR.mkdir(exist_ok=True)

leads = []
with open(CSV_IN, "r", encoding="utf-8-sig") as fh:
    for i, row in enumerate(csv.DictReader(fh), 1):
        row["id"] = i
        leads.append(row)
leads = leads[:100]

cnpj_by_id = {}
if os.path.exists(CNPJ_JSON):
    with open(CNPJ_JSON, "r", encoding="utf-8") as fh:
        for c in json.load(fh):
            cnpj_by_id[c["id"]] = c

enriched = []
for lead in leads:
    lid = lead["id"]
    cnpj_data = cnpj_by_id.get(lid, {})

    socios = []
    if cnpj_data.get("qsa"):
        socios = [s["nome"] for s in cnpj_data["qsa"]][:3]

    enriched.append({
        "id": lid,
        "nome": lead["nome"],
        "telefone": lead.get("telefone", ""),
        "whatsapp": lead.get("whatsapp", ""),
        "nota_maps": lead.get("nota"),
        "avaliacoes_maps": lead.get("avaliacoes"),
        "recencia_review_dias": lead.get("recencia_dias"),
        "categoria_maps": lead.get("categoria"),
        "site": lead.get("site", ""),
        "endereco": lead.get("endereco", ""),
        "maps_url": lead.get("maps", ""),
        "cnpj": cnpj_data.get("cnpj"),
        "razao_social": cnpj_data.get("razao_social"),
        "nome_fantasia": cnpj_data.get("nome_fantasia"),
        "data_abertura": cnpj_data.get("data_inicio_atividade"),
        "capital_social": cnpj_data.get("capital_social"),
        "porte_receita": cnpj_data.get("porte"),
        "cnae_principal": cnpj_data.get("cnae_principal"),
        "socios_cnpj": socios,
    })

for i in range(10):
    lote = enriched[i*10:(i+1)*10]
    if not lote:
        break
    lote_path = OUT_DIR / f"lote_v2_{i+1}.json"
    with open(str(lote_path), "w", encoding="utf-8") as fh:
        json.dump(lote, fh, ensure_ascii=False, indent=2)
    com_cnpj = sum(1 for l in lote if l.get("cnpj"))
    com_dono = sum(1 for l in lote if l.get("socios_cnpj"))
    print(f"Lote v2 {i+1}: {len(lote)} leads | {com_cnpj} com CNPJ | {com_dono} com socios")

total_cnpj = sum(1 for l in enriched if l.get("cnpj"))
total_donos = sum(1 for l in enriched if l.get("socios_cnpj"))
print(f"\nTOTAIS: {total_cnpj}/{len(enriched)} com CNPJ | {total_donos}/{len(enriched)} com socios")
