import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import modelo as m
from calibrar import achar_beta
from dados_bcb import somar_mt
from dados_publicos import tratar_pam


class Estresse(unittest.TestCase):
    def setUp(self):
        self.p = m.carregar_premissas()
        self.c = m.gerar_carteira(1)

    def total(self, q, carteira=None, p=None):
        return m.resumir(m.estressar(carteira or self.c, q, p or self.p))["total"]

    def test_sem_queda_nao_muda_nada(self):
        self.assertAlmostEqual(self.total(0)["delta"], 0, places=4)

    def test_queda_maior_perda_maior(self):
        perdas = [self.total(q)["perda"] for q in (0, 0.1, 0.25, 0.4)]
        self.assertEqual(perdas, sorted(perdas))

    def test_produtor_todo_travado_sem_arrendamento_mantem_caixa(self):
        t = dict(next(t for t in self.c if t["segmento"] == "produtor"),
                 frac_travada=1, frac_arrendada=0)
        self.assertAlmostEqual(m.caixa(t, 0.25, self.p), m.caixa(t, 0, self.p))

    def test_industria_ganha_se_derivados_caem_menos_que_a_soja(self):
        t = dict(next(t for t in self.c if t["segmento"] == "industria"), estoque_soja=0)
        self.assertGreater(m.caixa(t, 0.25, self.p), m.caixa(t, 0, self.p))

    def test_contagio_reduz_caixa_do_comerciante(self):
        t = next(t for t in self.c if t["segmento"] == "comerciante")
        self.assertLess(m.caixa(t, 0.25, self.p, 0.1), m.caixa(t, 0.25, self.p))

    def test_pd_fica_entre_zero_e_um(self):
        self.assertTrue(all(0 <= x["pd"] <= 1 for x in m.estressar(self.c, 0.6, self.p)))
        self.assertEqual(m.pd_estressada(1.0, 2, 0, 1.5), 1.0)

    def test_csv_ida_e_volta(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "c.csv"
            m.salvar_carteira(self.c, caminho)
            self.assertAlmostEqual(self.total(0.25, m.ler_carteira(caminho))["perda"],
                                   self.total(0.25)["perda"], places=2)

    def test_csv_do_excel_em_portugues(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "c.csv"
            caminho.write_text(
                "id;segmento;saldo;pd;lgd;garantia;servico_divida;receita;margem;frac_soja\n"
                "1;transportadora;1.000,50;0,04;0,4;maquina;300;2000;0,15;0,5\n", encoding="utf-8-sig")
            t = m.ler_carteira(caminho)[0]
            self.assertEqual((t["saldo"], t["pd"]), (1000.5, 0.04))

    def test_pam_ignora_municipio_sem_dado(self):
        def linha(cod, var, v):
            return {"D1C": cod, "D1N": "X - MT", "D2C": var, "D3N": "2025", "V": v}
        dados = [{}] + [linha("1", v, "10") for v in ("214", "215", "216")] + [linha("2", "214", "-")]
        self.assertEqual([x["codigo"] for x in tratar_pam(dados)], ["1"])

    def test_soma_so_mato_grosso(self):
        cab = "data_base;uf;cliente;modalidade;cnae_ocupacao;carteira_ativa;vencido_acima_de_90_dias;ativo_problematico"
        csv = io.StringIO("\n".join([cab, "d;MT;PF;m;c;10,5;1,0;2,0", "d;MT;PF;m;c;0,5;0;0",
                                     "d;GO;PF;m;c;99;9;9"]))
        self.assertEqual(dict(somar_mt(csv)), {("d", "PF", "m", "c"): [11.0, 1.0, 2.0]})

    def test_beta_reproduz_a_alta_pedida(self):
        beta = achar_beta(self.c, self.p, 0.4, 0.002, 0.03)
        prod = [dict(t) for t in self.c if t["segmento"] == "produtor"]
        atual = m.resumir(m.estressar(prod, 0, self.p))["produtor"]["pd_base"]
        for x in prod:
            x["pd"] *= 0.002 / atual
        r = m.resumir(m.estressar(prod, 0.4, {**self.p, "beta_pd": beta}))["produtor"]
        self.assertAlmostEqual(r["pd"], 0.03, places=4)

    def test_csv_invalido_avisa(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "c.csv"
            caminho.write_text("id,segmento,garantia\n1,produtor,terra\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "saldo"):
                m.ler_carteira(caminho)


if __name__ == "__main__":
    unittest.main()
