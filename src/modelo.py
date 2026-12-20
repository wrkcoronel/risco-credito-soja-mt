"""Teste de estresse da carteira de crédito a uma queda no preço da soja.

Para cada tomador: a queda altera o caixa, o caixa altera a cobertura da dívida,
a cobertura altera a PD. Perda esperada = PD x LGD x saldo.
"""
import argparse
import csv
import json
import math
import random
from pathlib import Path

from dados_publicos import ler_municipios

RAIZ = Path(__file__).resolve().parent.parent
SEGMENTOS = ["produtor", "transportadora", "comerciante", "industria"]
NOMES = {"produtor": "Produtores", "transportadora": "Transportadoras",
         "comerciante": "Comerciantes", "industria": "Indústrias"}

COMUNS = ["id", "segmento", "saldo", "pd", "lgd", "garantia", "servico_divida"]
ESPECIFICAS = {
    "produtor": ["area_ha", "produtividade_sc", "custo_ha", "frac_arrendada",
                 "frac_travada", "outra_renda"],
    "transportadora": ["receita", "margem", "frac_soja"],
    "comerciante": ["receita", "margem", "frac_soja", "estoque_soja",
                    "frac_hedge", "recebiveis_produtores"],
    "industria": ["receita", "margem", "frac_soja", "estoque_soja", "frac_hedge"],
}
COLUNAS = COMUNS + ["municipio"] + sorted({c for cs in ESPECIFICAS.values() for c in cs})


def carregar_premissas(caminho=RAIZ / "premissas.json"):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- carteira

def gerar_carteira(semente=42, municipios=(), coe_ha=5747.38):
    """Carteira FICTÍCIA de R$ 1 bilhão, só para demonstrar o método."""
    r = random.Random(semente)
    u = r.uniform
    perfis = {  # quantidade, saldo total, PD base, LGD base
        "produtor": (800, 600e6, 0.035, 0.35),
        "transportadora": (90, 100e6, 0.045, 0.45),
        "comerciante": (60, 180e6, 0.030, 0.45),
        "industria": (15, 120e6, 0.020, 0.40),
    }
    carteira = []
    for seg, (n, total, pd, lgd) in perfis.items():
        pesos = [r.lognormvariate(0, 0.8) for _ in range(n)]
        for i, peso in enumerate(pesos, 1):
            saldo = total * peso / sum(pesos)
            t = {"id": f"{seg[:4]}-{i:04d}", "segmento": seg, "saldo": saldo,
                 "pd": pd * u(0.5, 1.5), "lgd": lgd * u(0.8, 1.2),
                 "servico_divida": saldo * u(0.30, 0.60)}
            if seg == "produtor":
                area = saldo / u(3000, 6000)
                if municipios:  # sorteia pela área plantada e usa a produtividade local (IBGE)
                    mun = r.choices(municipios, [x["area_ha"] for x in municipios])[0]
                    t["municipio"] = mun["municipio"]
                    produtividade = mun["producao_t"] * 1000 / 60 / mun["area_ha"] * u(0.88, 1.12)
                else:
                    produtividade = u(55, 69)
                t.update(garantia=r.choices(["terra", "maquina", "graos"], [5, 3, 2])[0],
                         area_ha=area, produtividade_sc=produtividade, custo_ha=coe_ha * u(0.9, 1.1),
                         frac_arrendada=r.choice([0, 0, u(0.2, 0.6), u(0.6, 1)]),
                         frac_travada=u(0, 0.6), outra_renda=area * u(300, 1500))
            else:
                margem = {"transportadora": u(0.10, 0.22), "comerciante": u(0.04, 0.09),
                          "industria": u(0.06, 0.12)}[seg]
                receita = t["servico_divida"] * u(1.2, 2.2) / margem
                t.update(receita=receita, margem=margem)
                if seg == "transportadora":
                    t.update(garantia="maquina", frac_soja=u(0.2, 0.8))
                else:
                    t.update(garantia="graos" if r.random() < 0.5 else "recebiveis",
                             frac_soja=u(0.3, 0.8), estoque_soja=receita * u(0.02, 0.08),
                             frac_hedge=u(0.4, 0.9))
                if seg == "comerciante":
                    t["recebiveis_produtores"] = receita * u(0.05, 0.20)
            carteira.append(t)
    return carteira


def salvar_carteira(carteira, caminho):
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLUNAS, restval="")
        w.writeheader()
        w.writerows(carteira)


def ler_carteira(caminho):
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        # o Excel em português grava com ";" e vírgula decimal
        sep = ";" if ";" in f.readline() else ","
        f.seek(0)
        linhas = list(csv.DictReader(f, delimiter=sep))
    carteira = []
    for n, linha in enumerate(linhas, 2):
        seg = linha.get("segmento")
        if seg not in ESPECIFICAS:
            raise ValueError(f"linha {n}: segmento inválido: {seg!r}")
        t = {"id": linha.get("id"), "segmento": seg, "garantia": linha.get("garantia")}
        if t["garantia"] not in ("terra", "maquina", "graos", "recebiveis"):
            raise ValueError(f"linha {n}: garantia inválida: {t['garantia']!r}")
        for c in COMUNS[2:5] + ["servico_divida"] + ESPECIFICAS[seg]:
            try:
                valor = linha[c]
                if sep == ";" and "," in valor:
                    valor = valor.replace(".", "").replace(",", ".")
                t[c] = float(valor)
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"linha {n}: coluna {c!r} ausente ou não numérica") from None
        if not (0 <= t["pd"] <= 1 and 0 <= t["lgd"] <= 1):
            raise ValueError(f"linha {n}: pd e lgd devem estar entre 0 e 1")
        carteira.append(t)
    if not carteira:
        raise ValueError("carteira vazia")
    return carteira


# ---------------------------------------------------------------- estresse

def caixa(t, q, p, perda_recebiveis=0.0):
    """Caixa anual disponível para a dívida, com queda q no preço da soja."""
    seg = t["segmento"]
    if seg == "produtor":
        preco_queda = p["preco_base"] * (1 - q)
        trava = min(1.0, t["frac_travada"] * p["trava_mult"])
        # a parte travada mantém o preço antigo
        preco_venda = trava * p["preco_base"] + (1 - trava) * preco_queda
        # arrendamento é pago em sacas, então também barateia
        arrendamento = t["frac_arrendada"] * p["arrendamento_sc"] * preco_queda
        por_ha = (t["produtividade_sc"] * preco_venda
                  - t["custo_ha"] * p["custo_mult"] - arrendamento)
        return t["area_ha"] * por_ha + t["outra_renda"]

    base = t["receita"] * t["margem"]
    receita_soja = t["receita"] * t["frac_soja"]
    if seg == "transportadora":
        return base - receita_soja * q * p["repasse_frete"]

    estoque = t["estoque_soja"] * (1 - t["frac_hedge"]) * q
    if seg == "comerciante":
        margem_menor = receita_soja * q * t["margem"]
        calote = t["recebiveis_produtores"] * perda_recebiveis
        return base - margem_menor - estoque - calote
    # indústria: a matéria-prima barateia, mas farelo e óleo também
    spread = receita_soja * q * (p["custo_soja_industria"] - p["repasse_derivados"])
    return base + spread - estoque


def pd_estressada(pd, cobertura_base, cobertura_nova, beta):
    if pd <= 0 or pd >= 1:
        return pd
    limitar = lambda x: max(-1.0, min(3.0, x))
    z = math.log(pd / (1 - pd)) + beta * (limitar(cobertura_base) - limitar(cobertura_nova))
    return 1 / (1 + math.exp(-z))


def avaliar(t, q, p, perda_recebiveis=0.0):
    servico = max(t["servico_divida"], 1.0)
    novo = caixa(t, q, p, perda_recebiveis)
    pd = pd_estressada(t["pd"], caixa(t, 0.0, p) / servico, novo / servico, p["beta_pd"])
    lgd = min(1.0, t["lgd"] + q * p["lgd_sensibilidade"][t["garantia"]])
    return {"id": t["id"], "segmento": t["segmento"], "saldo": t["saldo"],
            "pd_base": t["pd"], "pd": pd,
            "perda_base": t["pd"] * t["lgd"] * t["saldo"],
            "perda": pd * lgd * t["saldo"],
            "caixa_negativo": novo < 0,
            "sem_cobertura": novo < t["servico_divida"]}


def estressar(carteira, q, p):
    produtores = [avaliar(t, q, p) for t in carteira if t["segmento"] == "produtor"]
    # contágio: calote adicional dos produtores atinge quem vende a prazo para eles
    saldo = sum(x["saldo"] for x in produtores)
    delta_pd = sum((x["pd"] - x["pd_base"]) * x["saldo"] for x in produtores) / saldo if saldo else 0.0
    perda_receb = max(0.0, delta_pd) * p["lgd_recebiveis_comerciante"]
    outros = [avaliar(t, q, p, perda_receb) for t in carteira if t["segmento"] != "produtor"]
    return produtores + outros


def resumir(resultado):
    """Totais por segmento e da carteira."""
    def somar(linhas):
        saldo = sum(x["saldo"] for x in linhas)
        media = lambda chave: sum(x[chave] * x["saldo"] for x in linhas) / saldo if saldo else 0.0
        base = sum(x["perda_base"] for x in linhas)
        perda = sum(x["perda"] for x in linhas)
        return {"saldo": saldo, "perda_base": base, "perda": perda, "delta": perda - base,
                "pd_base": media("pd_base"), "pd": media("pd"),
                "sem_cobertura": media("sem_cobertura")}

    resumo = {s: somar([x for x in resultado if x["segmento"] == s]) for s in SEGMENTOS}
    resumo["total"] = somar(resultado)
    return resumo


# ---------------------------------------------------------------- incerteza

def variar(p, nome, valor):
    if nome == "lgd_mult":
        return {**p, "lgd_sensibilidade": {k: v * valor for k, v in p["lgd_sensibilidade"].items()}}
    return {**p, nome: valor}


def delta_total(carteira, p, q):
    return resumir(estressar(carteira, q, p))["total"]["delta"]


def tornado(carteira, p):
    linhas = [(nome, delta_total(carteira, variar(p, nome, lo), p["queda"]),
               delta_total(carteira, variar(p, nome, hi), p["queda"]))
              for nome, (lo, hi) in p["incerteza"].items()]
    return sorted(linhas, key=lambda x: -abs(x[2] - x[1]))


def monte_carlo(carteira, p, rodadas=300):
    r = random.Random(p["semente"])
    deltas = []
    for _ in range(rodadas):
        sorteio = p
        for nome, (lo, hi) in p["incerteza"].items():
            sorteio = variar(sorteio, nome, r.triangular(lo, hi))
        deltas.append(delta_total(carteira, sorteio, p["queda"]))
    deltas.sort()
    return {k: deltas[int(q * (len(deltas) - 1))] for k, q in
            (("p10", 0.10), ("p50", 0.50), ("p90", 0.90))}


# ---------------------------------------------------------------- execução

def main():
    from relatorio import mi, gerar_html

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carteira", help="CSV da carteira real (padrão: carteira fictícia)")
    ap.add_argument("--queda", type=float, help="queda no preço, ex.: 0.25")
    ap.add_argument("--saida", default=str(RAIZ / "saida"))
    a = ap.parse_args()

    p = carregar_premissas()
    if a.queda is not None:
        p["queda"] = a.queda
    if not 0 <= p["queda"] < 1:
        ap.error("--queda deve estar entre 0 e 1 (ex.: 0.25 para 25%)")
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)

    municipios = ler_municipios()
    ficticia = not a.carteira
    if ficticia:
        carteira = gerar_carteira(p["semente"], municipios, p["coe_ha"])
        salvar_carteira(carteira, saida / "carteira_ficticia.csv")
    else:
        carteira = ler_carteira(a.carteira)

    resultado = estressar(carteira, p["queda"], p)
    resumo = resumir(resultado)
    cenarios = {q / 100: resumir(estressar(carteira, q / 100, p))["total"] for q in range(0, 45, 5)}
    faixa = monte_carlo(carteira, p)
    antes = resumir(estressar(carteira, 0.0, p))

    with open(saida / "resultado_por_tomador.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, resultado[0].keys())
        w.writeheader()
        w.writerows(resultado)
    (saida / "relatorio.html").write_text(
        gerar_html(p, resumo, cenarios, tornado(carteira, p), faixa, ficticia, antes, municipios), encoding="utf-8")

    print(f"Queda de {p['queda']:.0%}" + ("  (carteira FICTÍCIA)" if ficticia else ""))
    print(f"{'segmento':16}{'saldo':>10}{'PD base':>9}{'PD estr.':>9}{'perda base':>12}{'perda estr.':>12}{'s/ cobert.':>11}")
    for s, x in resumo.items():
        print(f"{NOMES.get(s, 'TOTAL'):16}{mi(x['saldo']):>10}{x['pd_base']:>9.1%}{x['pd']:>9.1%}"
              f"{mi(x['perda_base']):>12}{mi(x['perda']):>12}{x['sem_cobertura']:>11.0%}")
    t = resumo["total"]
    print(f"Perda adicional: R$ {mi(t['delta'])} mi ({t['delta'] / p['patrimonio']:.1%} do patrimônio); "
          f"faixa P10-P90: {mi(faixa['p10'])} a {mi(faixa['p90'])} mi")
    for q, x in cenarios.items():
        print(f"  queda {q:>4.0%}: perda adicional R$ {mi(x['delta'])} mi")
    print("Relatório:", saida / "relatorio.html")


if __name__ == "__main__":
    main()
