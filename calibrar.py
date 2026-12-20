"""Calibra beta_pd em um único episódio: a queda da soja em MT de 2022 para 2024."""
import csv
from collections import defaultdict

import modelo as m
from dados_publicos import ler_municipios

TRATADOS = m.RAIZ / "dados" / "tratados"


def ler(nome):
    with open(TRATADOS / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def serie_rural(coluna="vencido_acima_de_90_dias"):
    """Fração do crédito rural de MT marcada em `coluna`, por mês."""
    total = defaultdict(lambda: [0.0, 0.0])
    for x in ler("scr_mt.csv"):
        if x["modalidade"].startswith("Financiamentos rurais"):
            total[x["data_base"][:7]][0] += float(x[coluna])
            total[x["data_base"][:7]][1] += float(x["carteira_ativa"])
    return {mes: parte / carteira for mes, (parte, carteira) in sorted(total.items())}


def media(valores):
    return sum(valores) / len(valores)


def por_ano(serie, ano):
    return media([v for mes, v in serie.items() if mes.startswith(str(ano))])


def historico():
    precos = {int(x["ano"]): float(x["reais_por_saca"]) for x in ler("preco_soja_mt.csv")}
    serie = serie_rural()
    anual = {a: por_ano(serie, a) for a in sorted({int(mes[:4]) for mes in serie})}
    return {"precos": precos, "atraso": anual, "queda": 1 - precos[2024] / precos[2022],
            "ultimo_mes": list(serie)[-1]}


def episodios():
    """Antes (2022) e depois, em duas medidas e duas janelas."""
    saida = []
    for nome, coluna in (("atraso acima de 90 dias", "vencido_acima_de_90_dias"),
                         ("ativo problemático", "ativo_problematico")):
        serie = serie_rural(coluna)
        # a Resolução 4.966 mudou a classificação em jan/2025: desconta o degrau
        degrau = serie["2025-01"] - serie["2024-12"] if coluna == "ativo_problematico" else 0.0
        for janela, depois in (("2025", por_ano(serie, 2025)),
                               ("últimos 12 meses", media(list(serie.values())[-12:]))):
            saida.append((nome, janela, por_ano(serie, 2022), depois - degrau))
    return saida


def achar_beta(carteira, p, queda, antes, depois):
    """Beta que leva a PD dos produtores de `antes` a `depois`, por bissecção."""
    # a base do modelo é posta no nível observado, para comparar a mesma medida
    produtores = [t for t in carteira if t["segmento"] == "produtor"]
    saldo = sum(t["saldo"] for t in produtores)
    fator = antes / (sum(t["pd"] * t["saldo"] for t in produtores) / saldo)
    ancorada = [{**t, "pd": t["pd"] * fator} for t in produtores]
    baixo, alto = 0.0, 10.0
    for _ in range(40):
        beta = (baixo + alto) / 2
        pd = m.resumir(m.estressar(ancorada, queda, {**p, "beta_pd": beta}))["produtor"]["pd"]
        baixo, alto = (beta, alto) if pd < depois else (baixo, beta)
    return beta


def main():
    p = m.carregar_premissas()
    carteira = m.gerar_carteira(p["semente"], ler_municipios(), p["coe_ha"])
    h = historico()
    p2022 = {**p, "preco_base": h["precos"][2022]}
    print(f"queda do preço 2022-2024: {h['queda']:.1%}")
    for nome, janela, antes, depois in episodios():
        beta = achar_beta(carteira, p2022, h["queda"], antes, depois)
        print(f"{nome:24} {janela:17} {antes:.2%} -> {depois:.2%}  beta {beta:.2f}")


if __name__ == "__main__":
    main()
