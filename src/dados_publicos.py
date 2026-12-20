"""Baixa dados públicos e grava em dados/. O modelo depois roda sem internet."""
import csv
import json
import urllib.request
from datetime import date
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "dados"
TRATADO = DADOS / "tratados" / "soja_mt.csv"
# IBGE, Produção Agrícola Municipal (tabela 5457): soja, municípios de MT, último ano.
URL_PAM = ("https://apisidra.ibge.gov.br/values/t/5457/n6/in%20n3%2051/v/214,215,216"
           "/p/last%201/c782/40124")
VARIAVEIS = {"214": "producao_t", "215": "valor_mil", "216": "area_ha"}


def tratar_pam(linhas):
    """Converte a resposta do SIDRA em uma linha por município com os três valores."""
    municipios = {}
    for x in linhas[1:]:  # a primeira linha é o cabeçalho
        if not x["V"].isdigit():  # "-" (zero), "X" (sigilo) e "..." (indisponível)
            continue
        m = municipios.setdefault(x["D1C"], {"codigo": x["D1C"], "ano": x["D3N"],
                                             "municipio": x["D1N"].removesuffix(" - MT")})
        m[VARIAVEIS[x["D2C"]]] = int(x["V"])
    completos = [m for m in municipios.values() if all(m.get(v) for v in VARIAVEIS.values())]
    return sorted(completos, key=lambda m: -m["valor_mil"])


def ler_municipios(caminho=TRATADO):
    if not Path(caminho).exists():
        return []
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        return [{**m, **{v: int(m[v]) for v in VARIAVEIS.values()}} for m in csv.DictReader(f)]


def main():
    with urllib.request.urlopen(URL_PAM, timeout=60) as resposta:
        bruto = resposta.read()
    municipios = tratar_pam(json.loads(bruto))
    if not municipios:
        raise SystemExit("o IBGE não devolveu dados")
    (DADOS / "brutos").mkdir(parents=True, exist_ok=True)
    TRATADO.parent.mkdir(parents=True, exist_ok=True)
    (DADOS / "brutos" / "ibge_pam_soja_mt.json").write_bytes(bruto)
    (DADOS / "brutos" / "ibge_pam_soja_mt.fonte.txt").write_text(
        f"{URL_PAM}\nbaixado em {date.today().isoformat()}\n", encoding="utf-8")
    with open(TRATADO, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, municipios[0].keys())
        w.writeheader()
        w.writerows(municipios)
    print(f"{len(municipios)} municípios, ano {municipios[0]['ano']}: {TRATADO}")


if __name__ == "__main__":
    main()
