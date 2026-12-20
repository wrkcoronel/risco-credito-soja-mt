"""Relatório HTML com gráficos em SVG, sem dependências."""
import re
from html import escape

from calibrar import historico
from modelo import NOMES, RAIZ, SEGMENTOS

DESTAQUE, CINZA = "var(--destaque)", "var(--cinza)"
ROTULOS = {
    "beta_pd": "Sensibilidade da PD ao caixa",
    "custo_mult": "Custo de produção",
    "trava_mult": "Volume de soja travado",
    "repasse_frete": "Repasse da queda ao frete",
    "repasse_derivados": "Repasse da queda a farelo e óleo",
    "lgd_mult": "Desvalorização das garantias",
}


def mi(valor):
    return f"{valor / 1e6:.1f}".replace(".", ",")


def pct(valor):
    return f"{valor * 100:.1f}%".replace(".", ",")


def barras(itens, destaque):
    """Barras horizontais a partir de zero; aceita valores negativos."""
    lo = min(0, *(v for _, v in itens))
    hi = max(0, *(v for _, v in itens))
    escala = 420 / ((hi - lo) or 1)
    zero = 190 - lo * escala
    s = [f'<svg viewBox="0 0 720 {len(itens) * 30}" role="img">']
    for i, (nome, v) in enumerate(itens):
        y = i * 30
        x, w = zero + min(v, 0) * escala, abs(v) * escala
        cor = DESTAQUE if nome == destaque else CINZA
        s.append(f'<text x="0" y="{y + 19}">{escape(nome)}</text>'
                 f'<rect x="{x:.1f}" y="{y + 6}" width="{w:.1f}" height="18" fill="{cor}"/>'
                 f'<text x="{max(zero + v * escala, zero) + 6:.1f}" y="{y + 19}">{mi(v)}</text>')
    return "".join(s) + "</svg>"


def colunas(itens, destaque, fmt=mi):
    """Colunas verticais para a série ordenada de quedas (valores não negativos)."""
    hi = max(v for _, v in itens) or 1
    s = ['<svg viewBox="0 0 720 230" role="img">']
    for i, (nome, v) in enumerate(itens):
        x, h = i * 80 + 10, max(v, 0) / hi * 180
        cor = DESTAQUE if nome == destaque else CINZA
        s.append(f'<rect x="{x}" y="{205 - h:.1f}" width="56" height="{h:.1f}" fill="{cor}"/>'
                 f'<text x="{x + 28}" y="{199 - h:.1f}" text-anchor="middle">{fmt(v)}</text>'
                 f'<text x="{x + 28}" y="223" text-anchor="middle">{nome}</text>')
    return "".join(s) + "</svg>"


def linha(itens, destaque, fmt, anos):
    """Série no tempo; os dois gráficos usam o mesmo eixo de anos."""
    hi = max(itens.values()) or 1
    pos = {a: (50 + i * 620 / (len(anos) - 1), 100 - itens[a] / hi * 72) for i, a in enumerate(anos) if a in itens}
    pontos = " ".join(f"{x:.0f},{y:.0f}" for x, y in pos.values())
    s = [f'<svg viewBox="0 0 720 128" role="img"><polyline points="{pontos}" fill="none" stroke="var(--serie)" stroke-width="3"/>']
    for a in anos:
        x = 50 + anos.index(a) * 620 / (len(anos) - 1)
        s.append(f'<text x="{x:.0f}" y="123" text-anchor="middle">{a}</text>')
    for a, (x, y) in pos.items():
        cor = DESTAQUE if a in destaque else "var(--serie)"
        s.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="{cor}"/>'
                 f'<text x="{x:.0f}" y="{y - 10:.0f}" text-anchor="middle">{fmt(itens[a])}</text>')
    return "".join(s) + "</svg>"


def baixado_em(nome):
    """Data do download, lida do arquivo de fonte gravado ao lado do dado."""
    caminho = RAIZ / "dados" / "brutos" / nome
    achado = re.search(r"(\d{4})-(\d{2})-(\d{2})", caminho.read_text(encoding="utf-8")) if caminho.exists() else None
    return "/".join(reversed(achado.groups())) if achado else "sem registro"


def tabela(cabecalho, linhas):
    th = "".join(f"<th>{c}</th>" for c in cabecalho)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in linhas)
    return f"<div class='rolagem'><table><tr>{th}</tr>{tr}</table></div>"


CSS = """
:root{--fundo:#fafaf7;--texto:#1c2a1f;--suave:#68736a;--linha:#e5e5dc;--destaque:#2f6b3a;--cinza:#d8d3c4;--serie:#9c9684;--alerta:#8a5200;color-scheme:light}
html{background:var(--fundo)}
body{font:16px/1.55 system-ui,sans-serif;box-sizing:border-box;max-width:960px;min-height:100vh;margin:0 auto;padding:0 clamp(16px,6vw,72px);display:flex;flex-direction:column;background:var(--fundo);color:var(--texto)}
h1{font-size:clamp(26px,4vw,34px);line-height:1.2;font-weight:600;letter-spacing:-.01em;text-wrap:balance;margin:0 0 12px}
h2{font-size:19px;line-height:1.3;font-weight:600;margin:56px 0 4px;padding-top:32px;border-top:1px solid var(--linha);text-wrap:balance}
h2+p{margin-top:4px}
p{color:var(--suave)} li{margin-bottom:6px}
.numero{font-size:clamp(34px,6vw,52px);font-weight:700;letter-spacing:-.02em;margin:32px 0 4px;color:var(--texto)} .numero b{color:var(--destaque)}
svg{width:100%;height:auto;font-size:14px} svg text{fill:var(--texto)}
.rolagem{overflow-x:auto} table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid var(--linha);padding:5px 6px;text-align:right}
th:first-child,td:first-child{text-align:left} .aviso{color:var(--alerta);font-weight:600}
details{margin-top:56px;padding-top:24px;border-top:1px solid var(--linha)} summary{cursor:pointer;font-weight:600}
header,footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 16px;padding:20px 0;font-size:13px;color:var(--suave)}
header{border-bottom:1px solid var(--linha);margin-bottom:40px} header b{color:var(--texto);font-weight:600}
header b::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--destaque);margin-right:8px}
footer{margin-top:auto;border-top:1px solid var(--linha)} footer a{color:inherit}
details{margin-bottom:56px}
"""


def gerar_html(p, resumo, cenarios, tornado, faixa, ficticia, antes, municipios=()):
    q, t = p["queda"], resumo["total"]
    maior = max(SEGMENTOS, key=lambda s: resumo[s]["delta"])
    fatia = resumo[maior]["delta"] / t["delta"] if t["delta"] > 0 else 0
    aviso = ("<p class='aviso'>Exemplo com carteira fictícia: mostra o método, não o risco de uma "
             "cooperativa real.</p>" if ficticia else "")
    vezes = f"{t['perda'] / t['perda_base']:.1f}".replace(".", ",")
    reais = lambda v: f"R$ {v:.0f}"
    r = t["perda"] / t["perda_base"]
    efeito = "quase triplica" if 2.7 <= r < 3 else f"é multiplicada por {vezes}"

    h = historico()
    anos = sorted(set(h["precos"]) | set(h["atraso"]))
    ultimo = f"{h['ultimo_mes'][5:]}/{h['ultimo_mes'][:4]}"

    cen = [(f"{k:.0%}", x["delta"]) for k, x in cenarios.items()]
    passos = [b[1] - a[1] for a, b in zip(cen, cen[1:])]
    titulo_cen = ("Cada queda adicional custa mais que a anterior"
                  if all(b > a for a, b in zip(passos, passos[1:])) else "Quanto maior a queda, mais se perde")

    exemplo = ""
    lucas = next((m for m in municipios if m["municipio"] == p.get("municipio_foco")), None)
    if lucas:  # 1 hectare em terra própria, antes e depois da queda
        sacas = lucas["producao_t"] * 1000 / 60 / lucas["area_ha"]
        sobra = lambda preco_saca: f"{sacas * preco_saca - p['coe_ha']:,.0f}".replace(",", ".")
        exemplo = (f"<p>Exemplo: em 1 hectare próprio em {escape(lucas['municipio'])}, a soja {q:.0%} mais barata "
                   f"reduz a sobra de R$ {sobra(p['preco_base'])} para R$ {sobra(p['preco_base'] * (1 - q))}. "
                   "O preço cai, o custo não.</p>")
    seg = tabela(
        ["Segmento", "Saldo (R$ mi)", "PD antes", "PD depois", "Perda antes", "Perda depois"],
        [[NOMES.get(s, "<b>Total</b>"), mi(x["saldo"]), pct(x["pd_base"]), pct(x["pd"]),
          mi(x["perda_base"]), mi(x["perda"])] for s, x in resumo.items()])
    sens = tabela(
        ["Premissa (faixa testada)", "No valor baixo", "No valor alto"],
        [[f"{ROTULOS[n]} ({p['incerteza'][n][0]} a {p['incerteza'][n][1]})".replace('.', ','), mi(a), mi(b)]
         for n, a, b in tornado])
    ano_producao = municipios[0]["ano"] if municipios else "sem dado"
    datas = tabela(
        ["Dado", "Período", "Obtido em"],
        [["Produção e produtividade por município (IBGE)", ano_producao, baixado_em("ibge_pam_soja_mt.fonte.txt")],
         ["Preço médio anual da soja (IBGE)", f"{min(h['precos'])} a {max(h['precos'])}", baixado_em("scr_mt.fonte.txt")],
         ["Atraso do crédito (Banco Central)", f"{min(h['atraso'])} a {ultimo}", baixado_em("scr_mt.fonte.txt")],
         ["Preço de partida (Imea, via imprensa)", "18/12/2026", baixado_em("imea/fonte.txt")],
         ["Custo de produção (Imea)", "safra 2026/27", baixado_em("imea/fonte.txt")]])
    preco = f"{p['preco_base']:.2f}".replace(".", ",")
    preco_novo = f"{p['preco_base'] * (1 - q):.2f}".replace(".", ",")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estresse da soja na carteira de crédito</title>
<style>{CSS}</style></head><body>
<header><b>Risco de crédito da soja</b><span>Mato Grosso · dezembro de 2026</span></header>
<h1>Se a soja cair {q:.0%} em Mato Grosso, a perda esperada da carteira {efeito}</h1>
{aviso}
<p class="numero">R$ {mi(t['perda_base'])} mi → <b>R$ {mi(t['perda'])} mi</b></p>
<p>São R$ {mi(t['delta'])} milhões a mais, {pct(t['delta'] / p['patrimonio'])} do patrimônio
(entre R$ {mi(faixa['p10'])} e {mi(faixa['p90'])} milhões em 80% das simulações).
A saca iria de R$ {preco} para R$ {preco_novo}.</p>

<h2>Como se chega nesse número</h2>
<p><b>Preço cai → sobra menos caixa → sobe a chance de calote → a cooperativa espera perder mais.</b></p>
<p>O modelo faz essa conta para cada tomador. A perda esperada é a chance de calote, vezes a parte que
não se recupera, vezes o saldo devido.</p>
{exemplo}

<h2>Há um sinal no passado: a soja caiu {h['queda']:.0%} e o atraso rural subiu depois</h2>
<p>Preço médio da saca em Mato Grosso (IBGE, até {max(h['precos'])})</p>
{linha(h['precos'], (2022, 2024), reais, anos)}
<p>Crédito rural com mais de 90 dias de atraso (Banco Central; {max(h['atraso'])} até {ultimo})</p>
{linha(h['atraso'], (2025, 2026), pct, anos)}
<p>As duas coisas andaram juntas, mas juros, clima, recuperações judiciais e regras contábeis também pesaram.</p>

<h2>{NOMES[maior]} concentram {fatia:.0%} da perda adicional</h2>
<p>Perda esperada a mais, em R$ milhões</p>
{barras(sorted([(NOMES[s], resumo[s]["delta"]) for s in SEGMENTOS], key=lambda x: -x[1]), NOMES[maior])}

<h2>{titulo_cen}</h2>
<p>Perda esperada a mais, em R$ milhões, por tamanho da queda no preço</p>
{colunas(cen, f"{q:.0%}")}
<h2>O que investigar antes do vencimento</h2>
<ol>
<li><b>Listar quem deixa de cobrir a parcela</b>, começando por arrendatários com pouca soja travada, para renegociar. No cenário, eles somam {resumo['produtor']['sem_cobertura']:.0%} do saldo dos produtores.</li>
<li><b>Incentivar a trava de preço</b> nos novos custeios.</li>
<li><b>Medir quanto os comerciantes têm a receber</b> desses mesmos produtores.</li>
<li><b>Conferir se provisão e capital aguentam</b> o cenário.</li>
</ol>

<details><summary>Números por segmento, premissas e limites</summary>
{seg}
<p>Perda adicional (R$ mi) ao variar cada premissa. A que mais pesa é a primeira.</p>
{sens}
<p><b>Dados usados e suas datas</b></p>
{datas}
<p>Preço: {escape(p['fonte_preco'])}. Custo: {escape(p['fonte_custo'])}. Produtividade: IBGE.
Arrendamento, dívida e soja travada são suposições.</p>
<p>A sensibilidade do calote (0,8 a 2,3) vem de um único episódio, no crédito rural (que inclui pecuária),
e é aplicada a todos os segmentos. O atraso é saldo acumulado, não probabilidade de calote em um ano.
Choque de um ano, sem variar câmbio, clima ou juros. Não é cálculo de provisão pela Resolução CMN 4.966:
operações que migrem para o estágio 2 podem elevar a provisão mais do que o mostrado.</p>
</details>
<footer><span>Carteira fictícia · IBGE, Banco Central e Imea</span><a href="https://github.com/wrkcoronel/risco-credito-soja-mt">código no GitHub</a></footer>
</body></html>"""
