"""
Descarga cotizaciones históricas de Yahoo Finance con ``yfinance`` y las guarda
en ``datos/`` como CSV listo para el curso (columnas = tickers, índice = fecha).

Sirve para cualquier mercado: BMV (sufijo ``.MX``), Bolsa de Madrid (``.MC``),
EE. UU. (sin sufijo) e índices (prefijo ``^``, p. ej. ``^MXX`` para el S&P/BMV IPC).
Guía completa: ``docs/guia-datos-yahoo.md``.

Instalación:  pip install yfinance        (o bien: pip install -e ".[datos]")

Uso:
    python herramientas/descargar_yahoo.py --lista
    python herramientas/descargar_yahoo.py WALMEX.MX GFNORTEO.MX FEMSAUBD.MX --inicio 2024-01-01 --fin 2026-11-30
    python herramientas/descargar_yahoo.py WALMEX.MX ^MXX --precio ambos --dividendos

Diferencias con el código que suele circular (``auto_adjust=True`` y ``precios["Close"]``):
- ``--fin`` es INCLUSIVO (Yahoo trata ``end`` como exclusivo; el script suma un día).
- ``--precio`` elige entre el precio ajustado por dividendos (rendimientos, μ, σ, C, β)
  y el precio observado en el mercado (S0 para valuar derivados), o guarda ambos.
- Avisa de tickers sin datos: ``yfinance`` no lanza error cuando un ticker falla.

Si usas datos descargados en una actividad, adjunta el CSV a tu entrega.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

SUGERIDOS = {
    "BMV (México)": {
        "^MXX": "S&P/BMV IPC (índice de precios)",
        "WALMEX.MX": "Walmart de México",
        "GFNORTEO.MX": "Grupo Financiero Banorte",
        "FEMSAUBD.MX": "FEMSA",
        "AMXB.MX": "América Móvil",
        "GMEXICOB.MX": "Grupo México",
        "CEMEXCPO.MX": "Cemex",
        "BIMBOA.MX": "Grupo Bimbo",
        "GAPB.MX": "Grupo Aeroportuario del Pacífico",
        "ASURB.MX": "Grupo Aeroportuario del Sureste",
        "KOFUBL.MX": "Coca-Cola FEMSA",
        "AC.MX": "Arca Continental",
    },
    "Bolsa de Madrid (IBEX-35)": {
        "^IBEX": "IBEX-35 (índice)",
        "SAN.MC": "Banco Santander", "BBVA.MC": "BBVA", "ITX.MC": "Inditex",
        "IBE.MC": "Iberdrola", "TEF.MC": "Telefónica", "REP.MC": "Repsol",
    },
}

CAMPOS = {"ajustado": "Adj Close", "observado": "Close"}


# ---------------------------------------------------------------- funciones puras
# (no necesitan conexión ni yfinance: las prueba tests/test_descargar_yahoo.py)

def fin_exclusivo(fin: str | None) -> str | None:
    """Convierte una fecha final inclusiva 'AAAA-MM-DD' en el ``end`` exclusivo de Yahoo."""
    if fin is None:
        return None
    return (date.fromisoformat(fin) + timedelta(days=1)).isoformat()


def nombre_corto(ticker: str) -> str:
    """'WALMEX.MX' -> 'WALMEX'; '^MXX' -> 'MXX' (para nombres de archivo)."""
    return ticker.lstrip("^").split(".")[0]


def extraer_precios(crudo, tickers: list[str], campo: str):
    """
    Devuelve un DataFrame (fechas × tickers, en el orden pedido) con el ``campo``
    ('Adj Close' o 'Close') de la salida de ``yf.download``.

    Acepta las dos formas de columnas de ``yf.download``: (campo, ticker) con
    ``group_by='column'`` (la predeterminada) y (ticker, campo) con ``group_by='ticker'``.
    """
    import pandas as pd

    if crudo is None or crudo.empty:
        raise ValueError("Yahoo no devolvió datos: revisa los tickers, las fechas o la conexión.")
    cols = crudo.columns
    if isinstance(cols, pd.MultiIndex):
        if campo in cols.get_level_values(0):
            tabla = crudo[campo]
        elif campo in cols.get_level_values(1):
            tabla = crudo.xs(campo, axis=1, level=1)
        else:
            raise KeyError(f"La descarga no trae la columna '{campo}' "
                           "(con auto_adjust=True no existe 'Adj Close').")
    else:  # un solo ticker con multi_level_index=False
        if campo not in cols:
            raise KeyError(f"La descarga no trae la columna '{campo}'.")
        tabla = crudo[[campo]].rename(columns={campo: tickers[0]})
    faltan = [t for t in tickers if t not in tabla.columns]
    for t in faltan:  # yfinance omite a veces la columna de un ticker fallido
        tabla[t] = float("nan")
    tabla = tabla[tickers].copy()
    tabla.columns.name = None
    tabla.index.name = "fecha"
    return tabla


def tickers_sin_datos(precios) -> list[str]:
    """Tickers cuya columna está vacía (todo NaN): el ticker no existe o la descarga falló."""
    return [c for c in precios.columns if precios[c].isna().all()]


def alinear(precios):
    """Quita las filas con algún faltante (fechas no comunes). Devuelve (tabla, filas_quitadas)."""
    limpia = precios.dropna(how="any")
    return limpia, len(precios) - len(limpia)


def resumen(precios):
    """Una fila por ticker: primera y última fecha con dato, observaciones y faltantes."""
    import pandas as pd

    filas = {}
    for c in precios.columns:
        s = precios[c]
        validos = s.dropna()
        filas[c] = {
            "primera": validos.index.min().date() if len(validos) else None,
            "ultima": validos.index.max().date() if len(validos) else None,
            "observaciones": int(s.notna().sum()),
            "faltantes": int(s.isna().sum()),
        }
    return pd.DataFrame(filas).T


def eventos(crudo, tickers: list[str]):
    """Tabla larga (fecha, ticker, tipo, valor) con dividendos y splits distintos de cero."""
    import pandas as pd

    partes = []
    for tipo in ("Dividends", "Stock Splits"):
        try:
            t = extraer_precios(crudo, tickers, tipo)
        except KeyError:
            continue
        largo = t.stack().rename("valor").reset_index()
        largo.columns = ["fecha", "ticker", "valor"]
        largo = largo[largo["valor"] != 0]
        largo.insert(2, "tipo", "dividendo" if tipo == "Dividends" else "split")
        partes.append(largo)
    if not partes:
        return pd.DataFrame(columns=["fecha", "ticker", "tipo", "valor"])
    return pd.concat(partes).sort_values(["fecha", "ticker"]).reset_index(drop=True)


# ---------------------------------------------------------------- descarga

def descargar(tickers, inicio="2024-01-01", fin=None, intervalo="1d", dividendos=False):
    """Llama a ``yf.download`` con opciones explícitas y devuelve la tabla cruda."""
    import yfinance as yf

    return yf.download(
        tickers,
        start=inicio,
        end=fin_exclusivo(fin),
        interval=intervalo,
        auto_adjust=False,   # conserva 'Close' (observado) y 'Adj Close' (ajustado)
        actions=dividendos,  # añade 'Dividends' y 'Stock Splits'
        group_by="column",
        multi_level_index=True,
        progress=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tickers", nargs="*", help="símbolos de Yahoo Finance")
    p.add_argument("--inicio", default="2024-01-01", help="fecha inicial, inclusiva (AAAA-MM-DD)")
    p.add_argument("--fin", default=None, help="fecha final, INCLUSIVA (AAAA-MM-DD); por omisión, hoy")
    p.add_argument("--precio", choices=["ajustado", "observado", "ambos"], default="ajustado",
                   help="ajustado: rendimientos y carteras; observado: S0 para valuar; ambos: dos CSV")
    p.add_argument("--intervalo", choices=["1d", "1wk", "1mo"], default="1d")
    p.add_argument("--dividendos", action="store_true", help="guarda también dividendos y splits")
    p.add_argument("--conservar-faltantes", action="store_true",
                   help="no quitar las fechas en que falta algún ticker")
    p.add_argument("--salida", default=None, help="ruta del CSV (por omisión, datos/yahoo_<tickers>.csv)")
    p.add_argument("--lista", action="store_true", help="muestra tickers sugeridos")
    a = p.parse_args(argv)

    if a.lista or not a.tickers:
        for mercado, d in SUGERIDOS.items():
            print(f"\n{mercado}")
            for t, n in d.items():
                print(f"  {t:13s} {n}")
        print("\nOtros símbolos: https://finance.yahoo.com/ (buscador).")
        return 0

    crudo = descargar(a.tickers, a.inicio, a.fin, a.intervalo, a.dividendos)
    tipos = ["ajustado", "observado"] if a.precio == "ambos" else [a.precio]
    base = Path(a.salida) if a.salida else RAIZ / "datos" / f"yahoo_{'_'.join(nombre_corto(t) for t in a.tickers)}.csv"

    for tipo in tipos:
        precios = extraer_precios(crudo, a.tickers, CAMPOS[tipo])
        vacios = tickers_sin_datos(precios)
        if vacios:
            print(f"ERROR: sin datos para {', '.join(vacios)} (¿símbolo mal escrito?).", file=sys.stderr)
            return 1
        print(f"\nPrecio {tipo} ({CAMPOS[tipo]}):")
        print(resumen(precios).to_string())
        if not a.conservar_faltantes:
            precios, quitadas = alinear(precios)
            if quitadas:
                print(f"Se quitaron {quitadas} fechas en las que faltaba algún ticker.")
        destino = base if len(tipos) == 1 else base.with_name(f"{base.stem}_{tipo}{base.suffix}")
        destino.parent.mkdir(parents=True, exist_ok=True)
        precios.round(4).to_csv(destino)
        print(f"{len(precios)} filas guardadas en {destino}")

    if a.dividendos:
        ev = eventos(crudo, a.tickers)
        destino = base.with_name(f"{base.stem}_eventos{base.suffix}")
        ev.to_csv(destino, index=False)
        print(f"{len(ev)} dividendos/splits guardados en {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
