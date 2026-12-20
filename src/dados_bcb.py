"""Atraso do crédito em MT (Banco Central, SCR.data) e preço anual da soja (IBGE/PAM)."""
import csv
import io
import json
import urllib.request
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "dados"
BRUTOS = DADOS / "brutos" / "scr"
TRATADOS = DADOS / "tratados"
URL_SCR = "https://www.bcb.gov.br/pda/desig/scrdata_{}.zip"
ANOS = range(2021, 2027)
URL_PRECO = ("https://apisidra.ibge.gov.br/values/t/5457/n3/51/v/214,215"
             "/p/2021,2022,2023,2024,2025/c782/40124")
CHAVE = ["data_base", "cliente", "modalidade", "cnae_ocupacao"]
VALORES = ["carteira_ativa", "vencido_acima_de_90_dias", "ativo_problematico"]


def somar_mt(arquivo):
    """Soma as linhas de MT de um CSV mensal."""
    leitor = csv.reader(arquivo, delimiter=";")
    cab = next(leitor)
    uf = cab.index("uf")
    chave = [cab.index(c) for c in CHAVE]
    valor = [cab.index(c) for c in VALORES]
    totais = defaultdict(lambda: [0.0] * len(VALORES))
    for linha in leitor:
        if linha[uf] != "MT":
            continue
        soma = totais[tuple(linha[i] for i in chave)]
        for n, i in enumerate(valor):
            soma[n] += float(linha[i].replace(",", ".") or 0)
    return totais


def processar_ano(ano):
    caminho = BRUTOS / f"scrdata_{ano}.zip"
    if not caminho.exists():
        BRUTOS.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL_SCR.format(ano), caminho)
    linhas = []
    with zipfile.ZipFile(caminho) as z:
        for nome in sorted(z.namelist()):
            with z.open(nome) as f:
                totais = somar_mt(io.TextIOWrapper(f, encoding="utf-8-sig"))
            linhas += [[*k, *(round(v, 2) for v in soma)] for k, soma in totais.items()]
    return linhas


def gravar(nome, cabecalho, linhas):
    TRATADOS.mkdir(parents=True, exist_ok=True)
    with open(TRATADOS / nome, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)


def main():
    with urllib.request.urlopen(URL_PRECO, timeout=60) as r:
        pam = json.load(r)[1:]
    v = {(x["D3N"], x["D2C"]): int(x["V"]) for x in pam}
    anos = sorted({a for a, _ in v})
    # mil reais / toneladas -> reais por saca de 60 kg
    gravar("preco_soja_mt.csv", ["ano", "reais_por_saca"],
           [[a, round(v[a, "215"] * 1000 / v[a, "214"] * 0.06, 2)] for a in anos])
    with ProcessPoolExecutor(6) as ex:
        linhas = [l for ano in ex.map(processar_ano, ANOS) for l in ano]
    gravar("scr_mt.csv", CHAVE + VALORES, linhas)
    (DADOS / "brutos" / "scr_mt.fonte.txt").write_text(
        "\n".join([URL_SCR.format(a) for a in ANOS] + [URL_PRECO])
        + f"\nprocessado em {date.today().isoformat()}\n", encoding="utf-8")
    print(f"{len(linhas)} linhas")


if __name__ == "__main__":
    main()
