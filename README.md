# Risco de crédito da soja em Mato Grosso

**Quanto a perda esperada de uma cooperativa sobe se o preço da soja cair.**

[Ver o relatório](https://wrkcoronel.github.io/risco-credito-soja-mt/)

Com a soja 25% mais barata, a perda esperada vai de R$ 12,5 para R$ 37,1 milhões. A carteira é fictícia: o resultado mostra o método, não o risco de uma cooperativa real.

![Início do relatório](docs/relatorio.png)

## Uso

Requer só Python 3.9 ou mais novo. Os dados já tratados estão em `dados/tratados/`.

```
python src/modelo.py                  # gera saida/relatorio.html
python src/modelo.py --queda 0.4
python src/modelo.py --carteira minha.csv
python -m unittest discover tests
```

O CSV da carteira segue o formato de `saida/carteira_ficticia.csv`. Para atualizar a página publicada, copie `saida/relatorio.html` para `docs/index.html`.

Para baixar os dados de novo:

```
python src/dados_publicos.py          # IBGE
python src/dados_bcb.py               # Banco Central, cerca de 950 MB
python src/calibrar.py                # sensibilidade do calote
python src/estados.py                 # comparação entre estados
```

## Método

O preço muda o caixa de cada tomador, o caixa muda a chance de calote, e a perda esperada = chance de calote (PD) × parte que não se recupera (LGD) × saldo devido. As premissas ficam em `premissas.json`.

## Limites

- Carteira, arrendamento, dívida e soja travada são suposições.
- A sensibilidade do calote (0,8 a 2,3) vem de um único ciclo de preço, com outros fatores junto. Veja a [comparação entre estados](docs/comparacao_estados.md).
- O preço de partida (Imea, 18/12/2026) foi visto em reproduções na imprensa.
- Não é cálculo de provisão pela Resolução CMN 4.966.

Projeto feito com apoio de IA.
