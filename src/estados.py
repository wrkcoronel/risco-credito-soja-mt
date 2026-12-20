"""Compara o atraso do crédito rural e o preço da soja entre estados (BCB e IBGE)."""
import csv
import io
import json
import urllib.request
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from calibrar import ler, media
from dados_bcb import ANOS, BRUTOS, gravar

UFS = {"MT": "51", "GO": "52", "MS": "50", "PR": "41", "RS": "43"}
VALORES = ["carteira_ativa", "vencido_acima_de_90_dias", "ativo_problematico"]
URL_PRECO = ("https://apisidra.ibge.gov.br/values/t/5457/n3/" + ",".join(UFS.values())
             + "/v/214,215/p/2021,2022,2023,2024,2025/c782/40124")


def somar_ano(ano):
    """Crédito por mês, estado e tipo (rural ou o restante)."""
    total = defaultdict(lambda: [0.0] * len(VALORES))
    with zipfile.ZipFile(BRUTOS / f"scrdata_{ano}.zip") as z:
        for nome in z.namelist():
            with z.open(nome) as f:
                leitor = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig"), delimiter=";")
                cab = next(leitor)
                data, uf, mod = (cab.index(c) for c in ("data_base", "uf", "modalidade"))
                posicoes = [cab.index(c) for c in VALORES]
                for linha in leitor:
                    if linha[uf] in UFS:
                        tipo = "rural" if linha[mod].startswith("Financiamentos rurais") else "outros"
                        soma = total[linha[data][:7], linha[uf], tipo]
                        for n, i in enumerate(posicoes):
                            soma[n] += float(linha[i].replace(",", ".") or 0)
    return dict(total)


def baixar():
    with ProcessPoolExecutor(6) as ex:
        linhas = [[*chave, *(round(v, 2) for v in soma)]
                  for ano in ex.map(somar_ano, ANOS) for chave, soma in ano.items()]
    gravar("scr_estados.csv", ["mes", "uf", "tipo", *VALORES], sorted(linhas))
    with urllib.request.urlopen(URL_PRECO, timeout=60) as r:
        pam = json.load(r)[1:]
    v = {(x["D1C"], x["D3N"], x["D2C"]): int(x["V"]) for x in pam}
    gravar("preco_estados.csv", ["uf", "ano", "reais_por_saca"],
           [[uf, a, round(v[c, a, "215"] * 1000 / v[c, a, "214"] * 0.06, 2)]
            for uf, c in UFS.items() for a in map(str, range(2021, 2026))])


def comparar():
    precos = {(x["uf"], x["ano"]): float(x["reais_por_saca"]) for x in ler("preco_estados.csv")}
    linhas = ler("scr_estados.csv")
    anos = sorted({x["mes"][:4] for x in linhas})
    for coluna in VALORES[1:]:
        for tipo in ("rural", "outros"):
            print(f"\n{coluna} / carteira, crédito {tipo}, média do ano")
            print("UF  " + "".join(f"{a:>8}" for a in anos) + "   preço 22-24")
            for uf in UFS:
                taxa = [media([float(x[coluna]) / float(x["carteira_ativa"]) for x in linhas
                               if (x["uf"], x["tipo"]) == (uf, tipo) and x["mes"].startswith(a)])
                        for a in anos]
                queda = precos[uf, "2024"] / precos[uf, "2022"] - 1
                print(f"{uf}  " + "".join(f"{t:8.2%}" for t in taxa) + f"   {queda:+.0%}")


if __name__ == "__main__":
    baixar()
    comparar()
