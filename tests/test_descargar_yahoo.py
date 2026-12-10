"""
Pruebas de ``herramientas/descargar_yahoo.py`` SIN conexión: se construyen tablas
con la misma forma que devuelve ``yf.download`` (yfinance 1.x) y se comprueban
las funciones de limpieza y la escritura del CSV.
"""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RUTA = Path(__file__).resolve().parents[1] / "herramientas" / "descargar_yahoo.py"
spec = importlib.util.spec_from_file_location("descargar_yahoo", RUTA)
dy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dy)

TICKERS = ["WALMEX.MX", "GFNORTEO.MX", "^MXX"]


def crudo_simulado(tickers=TICKERS, group_by="column", acciones=False, n=6):
    """Tabla con la forma de yf.download(..., auto_adjust=False)."""
    fechas = pd.bdate_range("2026-11-23", periods=n)
    campos = ["Adj Close", "Close", "High", "Low", "Open", "Volume"]
    if acciones:
        campos += ["Dividends", "Stock Splits"]
    datos = {}
    for k, t in enumerate(tickers):
        close = 100.0 + 10 * k + np.arange(n)
        for c in campos:
            if c == "Adj Close":
                v = close * 0.97
            elif c == "Dividends":
                v = np.where(np.arange(n) == 2, 1.5, 0.0)
            elif c == "Stock Splits":
                v = np.zeros(n)
            else:
                v = close
            clave = (c, t) if group_by == "column" else (t, c)
            datos[clave] = v
    df = pd.DataFrame(datos, index=pd.DatetimeIndex(fechas, name="Date"))
    df.columns = pd.MultiIndex.from_tuples(df.columns, names=["Price", "Ticker"] if group_by == "column"
                                           else ["Ticker", "Price"])
    return df


def test_fin_inclusivo_se_convierte_en_exclusivo():
    assert dy.fin_exclusivo("2026-11-30") == "2026-12-01"
    assert dy.fin_exclusivo("2026-12-31") == "2027-01-01"
    assert dy.fin_exclusivo(None) is None


def test_nombre_corto():
    assert [dy.nombre_corto(t) for t in TICKERS] == ["WALMEX", "GFNORTEO", "MXX"]


@pytest.mark.parametrize("group_by", ["column", "ticker"])
def test_extraer_respeta_orden_y_campo(group_by):
    crudo = crudo_simulado(group_by=group_by)
    pedido = ["^MXX", "WALMEX.MX", "GFNORTEO.MX"]
    adj = dy.extraer_precios(crudo, pedido, "Adj Close")
    obs = dy.extraer_precios(crudo, pedido, "Close")
    assert list(adj.columns) == pedido
    assert adj.index.name == "fecha"
    assert np.allclose(adj.values, obs.values * 0.97)


def test_extraer_un_solo_ticker_sin_multiindex():
    crudo = crudo_simulado(tickers=["WALMEX.MX"])
    plano = crudo.droplevel("Ticker", axis=1)
    t = dy.extraer_precios(plano, ["WALMEX.MX"], "Close")
    assert list(t.columns) == ["WALMEX.MX"] and len(t) == 6


def test_adj_close_inexistente_da_error_claro():
    crudo = crudo_simulado().drop(columns="Adj Close", level=0)
    with pytest.raises(KeyError, match="Adj Close"):
        dy.extraer_precios(crudo, TICKERS, "Adj Close")


def test_descarga_vacia_da_error_claro():
    with pytest.raises(ValueError, match="no devolvió datos"):
        dy.extraer_precios(pd.DataFrame(), TICKERS, "Close")


def test_ticker_fallido_se_detecta():
    crudo = crudo_simulado()
    crudo[("Adj Close", "GFNORTEO.MX")] = np.nan
    t = dy.extraer_precios(crudo, TICKERS, "Adj Close")
    assert dy.tickers_sin_datos(t) == ["GFNORTEO.MX"]
    # columna ausente (otra forma de fallo de yfinance)
    t2 = dy.extraer_precios(crudo_simulado(tickers=TICKERS[:2]), TICKERS, "Close")
    assert dy.tickers_sin_datos(t2) == ["^MXX"]


def test_alinear_y_resumen():
    t = dy.extraer_precios(crudo_simulado(), TICKERS, "Close")
    t.iloc[1, 0] = np.nan
    limpia, quitadas = dy.alinear(t)
    assert quitadas == 1 and len(limpia) == 5 and not limpia.isna().any().any()
    r = dy.resumen(t)
    assert r.loc["WALMEX.MX", "faltantes"] == 1 and r.loc["^MXX", "observaciones"] == 6


def test_eventos_dividendos():
    ev = dy.eventos(crudo_simulado(acciones=True), TICKERS)
    assert list(ev.columns) == ["fecha", "ticker", "tipo", "valor"]
    assert len(ev) == 3 and set(ev["tipo"]) == {"dividendo"} and np.allclose(ev["valor"], 1.5)


def test_main_escribe_ambos_csv(tmp_path, monkeypatch, capsys):
    llamadas = {}

    def falso(tickers, inicio, fin, intervalo, dividendos):
        llamadas.update(fin=dy.fin_exclusivo(fin), dividendos=dividendos)
        return crudo_simulado(acciones=dividendos)

    monkeypatch.setattr(dy, "descargar", falso)
    salida = tmp_path / "prueba.csv"
    codigo = dy.main(TICKERS + ["--fin", "2026-11-30", "--precio", "ambos", "--dividendos",
                                "--salida", str(salida)])
    assert codigo == 0 and llamadas == {"fin": "2026-12-01", "dividendos": True}
    adj = pd.read_csv(tmp_path / "prueba_ajustado.csv", index_col="fecha")
    obs = pd.read_csv(tmp_path / "prueba_observado.csv", index_col="fecha")
    assert list(adj.columns) == TICKERS and np.allclose(adj.values, (obs.values * 0.97).round(4))
    assert len(pd.read_csv(tmp_path / "prueba_eventos.csv")) == 3


def test_main_falla_si_un_ticker_no_tiene_datos(tmp_path, monkeypatch):
    monkeypatch.setattr(dy, "descargar", lambda *a, **k: crudo_simulado(tickers=TICKERS[:2]))
    assert dy.main(TICKERS + ["--salida", str(tmp_path / "x.csv")]) == 1
    assert not (tmp_path / "x.csv").exists()


def test_lista_no_necesita_conexion(capsys):
    assert dy.main(["--lista"]) == 0
    assert "^MXX" in capsys.readouterr().out
