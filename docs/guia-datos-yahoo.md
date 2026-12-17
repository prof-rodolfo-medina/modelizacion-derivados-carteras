# Datos de mercado con Yahoo Finance (`yfinance`)

Guía complementaria de la **Sesión 7 (16/12/2026)**. Parte de un aporte de **Gerardo Adrián Álvarez del Castillo Sánchez** en el foro
«Pregúntale a tu profesor» (09/12/2026): un código breve para descargar cotizaciones históricas de la BMV.
Aquí se revisa ese código, se explica cada opción de `yf.download` y, sobre todo, **qué precio usar en cada
tema del curso**.

- Cuaderno para probar cada opción: [`herramientas/probar-yfinance.ipynb`](../herramientas/probar-yfinance.ipynb)
- Script para guardar el CSV en un paso: [`herramientas/descargar_yahoo.py`](../herramientas/descargar_yahoo.py)

> `yfinance` no es una API oficial de Yahoo: los datos son para uso personal y educativo, pueden tener
> errores y el servicio a veces no responde. Para un trabajo verificable, descarga una vez, guarda el CSV
> y adjúntalo a tu entrega.

## 1. Instalación

```bash
pip install yfinance              # o, desde la raíz del repositorio: pip install -e ".[datos]"
```

En Google Colab ya viene instalado. Comprueba la versión con `import yfinance as yf; print(yf.__version__)`:
esta guía se escribió con la **1.8**.

## 2. El código del foro, revisado

El código original funciona. Tiene un detalle de formato y tres puntos que conviene cambiar:

1. En el mensaje del foro, `python` quedó en un renglón propio dentro del bloque de código. Si se copia así,
   Python responde `NameError: name 'python' is not defined`. La etiqueta del lenguaje va junto a las comillas
   invertidas: ` ```python `.
2. `end` **no** incluye la fecha: con `end="2026-12-01"` el último dato es del 30/11/2026.
3. Con `auto_adjust=True` solo se obtiene el precio ajustado por dividendos. Para valuar derivados hace falta
   también el precio observado (§3); `auto_adjust=False` trae los dos.
4. `yf.download` no lanza error si un ticker falla: devuelve columnas vacías. Hay que comprobarlo.

```python
import numpy as np
import yfinance as yf

activos = ["WALMEX.MX", "GFNORTEO.MX", "FEMSAUBD.MX"]

precios = yf.download(
    activos,
    start="2024-01-01",
    end="2026-12-01",      # exclusivo: el último dato es del 30/11/2026
    auto_adjust=False,     # conserva 'Close' (observado) y 'Adj Close' (ajustado)
    progress=False,
)
if precios.empty:
    raise RuntimeError("Descarga vacía: revisa los tickers o intenta más tarde")

observado = precios["Close"][activos]      # S0 para valuar (Tema 7)
ajustado  = precios["Adj Close"][activos]  # rendimientos, μ, σ, C, β (Temas 6, 8–10)

vacios = [t for t in activos if ajustado[t].isna().all()]
if vacios:
    raise RuntimeError(f"Sin datos para {vacios}")

ajustado.to_csv("precios_ajustados.csv")   # congela los datos que usaste

rend = np.log(ajustado.dropna()).diff().dropna()
print("σ anual:\n", (rend.std() * np.sqrt(252)).round(4))
print("S0:\n", observado.ffill().iloc[-1])
```

## 3. ¿Qué precio uso?

Yahoo ofrece dos cierres:

- **`Close` (observado):** el precio al que se negoció la acción ese día. Yahoo ya lo corrige por *splits*
  (desdoblamientos), pero **no** por dividendos.
- **`Adj Close` (ajustado):** corrige además por dividendos. En cada fecha ex-dividendo t, multiplica todos los
  precios anteriores por f = 1 − D / Close₍t−1₎. Sus rendimientos son **rendimientos totales** (precio + dividendo).

| Uso en el curso | Precio | Motivo |
|---|---|---|
| Tema 4 · Hull-White (u, d a partir de datos) | Ajustado | Los días ex-dividendo no son caídas del activo. |
| Tema 6 · Estimar μ y σ | Ajustado | Mismo motivo; con el observado, σ sale sesgada al alza en esas fechas. |
| Tema 7 · S₀ en Black-Scholes o en un árbol | **Observado** (último cierre) | Es el precio de hoy. Los dividendos futuros se modelan aparte. |
| Temas 8–9 · m y C de una cartera | Ajustado | Rendimiento total de cada activo. |
| Tema 10 · β frente al IPC (`^MXX`) | Observado en ambos, o ajustado en ambos | `^MXX` es un índice de precios (no reinvierte dividendos): compara cosas equivalentes. |

**Dividendos en Black-Scholes (Tema 7).** Si la acción paga dividendos antes del vencimiento, usar S₀ sin más
sobrevalúa la call. Dos formas habituales:

- **Dividendo discreto D en t_D < T:** sustituir S₀ por S₀ − D·e^{−r·t_D} (es el d₀ de la paridad put-call
  del Tema 7).
- **Rendimiento continuo q:** sustituir S₀ por S₀·e^{−qT} en la fórmula. Una aproximación sencilla es
  q ≈ dividendos de los últimos 12 meses / S₀ (con `actions=True` se obtienen los dividendos).

Al final de la serie los dos precios coinciden, así que S₀ «sale bien» con cualquiera de los dos el último día.
El error aparece al **estimar** σ con el precio observado, o al **olvidar** los dividendos futuros.

## 4. Opciones de `yf.download`

| Opción | Valor por omisión | Qué hace | Recomendación para el curso |
|---|---|---|---|
| `tickers` | — | Uno (`"WALMEX.MX"`) o varios (lista). | Lista. |
| `start`, `end` | 99 años atrás, hoy | `start` **inclusivo**, `end` **exclusivo**. | Escribe `end` = día siguiente al último que quieras. |
| `period` | `"1mo"` si no hay fechas | `1d`, `5d`, `1mo`, `3mo`, `6mo`, `1y`, `2y`, `5y`, `10y`, `ytd`, `max`. Sustituye a `start`/`end`. | Fechas explícitas: hacen el trabajo reproducible. |
| `interval` | `"1d"` | `1d`, `1wk`, `1mo`, … (intradía solo para los últimos 60 días). | `1d`; con `1wk` o `1mo`, anualiza con 52 o 12 en lugar de 252. |
| `auto_adjust` | `True` | Ajusta todas las columnas OHLC y quita `Adj Close`. | `False`, para tener observado y ajustado. |
| `actions` | `False` | Añade `Dividends` y `Stock Splits`. | `True` si vas a valuar opciones sobre acciones con dividendos. |
| `repair` | `False` | Intenta corregir errores de Yahoo (precios ×100, saltos aislados). Añade `Repaired?`. | Pruébalo con series largas o poco líquidas. |
| `keepna` | `False` | Conserva las filas vacías que devuelve Yahoo. | `False`. |
| `group_by` | `"column"` | Columnas (precio, ticker); con `"ticker"`, (ticker, precio). | `"column"`: `tabla["Adj Close"]` da una tabla fechas × tickers. |
| `multi_level_index` | `True` | Con un solo ticker también devuelve dos niveles. `False` da columnas simples. | Tenlo presente si un código antiguo hacía `tabla["Close"]` con un ticker. |
| `rounding` | `False` | Redondea a la precisión que sugiere Yahoo. | `False` (redondea tú al guardar). |
| `progress` | `True` | Barra de progreso. | `False` en cuadernos. |
| `threads` | `True` | Descarga en paralelo. | `True`; si Yahoo limita las consultas, prueba `False`. |
| `timeout` | `10` | Segundos de espera por respuesta. | Súbelo si tu conexión es lenta. |

## 5. Símbolos

| Mercado | Formato | Ejemplos |
|---|---|---|
| BMV (México) | `EMISORA` + `SERIE` + `.MX` | `WALMEX.MX`, `GFNORTEO.MX`, `FEMSAUBD.MX`, `AMXB.MX`, `GMEXICOB.MX` |
| Índice S&P/BMV IPC | `^MXX` | mercado de referencia para β |
| Bolsa de Madrid | `TICKER.MC` | `SAN.MC`, `ITX.MC`, `IBE.MC`; índice `^IBEX` |
| EE. UU. | sin sufijo | `AAPL`, `MSFT`; índice `^GSPC` |

`python herramientas/descargar_yahoo.py --lista` muestra una lista sugerida. Para otros, usa el buscador de
<https://finance.yahoo.com/> y copia el símbolo exacto (la serie de la acción forma parte del símbolo).

## 6. El script `descargar_yahoo.py`

```bash
python herramientas/descargar_yahoo.py --lista
python herramientas/descargar_yahoo.py WALMEX.MX GFNORTEO.MX FEMSAUBD.MX ^MXX \
       --inicio 2024-01-01 --fin 2026-11-30 --precio ambos --dividendos
```

- `--fin` es **inclusivo** (el script suma un día antes de llamar a Yahoo).
- `--precio ajustado | observado | ambos` (por omisión, `ajustado`).
- `--dividendos` guarda también `..._eventos.csv` (fecha, ticker, tipo, valor).
- Avisa y se detiene si un ticker no trae datos; quita las fechas en que falta algún ticker
  (`--conservar-faltantes` para no hacerlo).
- Guarda en `datos/yahoo_<tickers>.csv`, que se lee con `mvdc.datos.cargar("yahoo_….csv")`.

## 7. Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `NameError: name 'python' is not defined` | Se copió la etiqueta del bloque de código. | Borra esa línea. |
| Tabla vacía, aviso `Failed download` | Símbolo mal escrito, emisora deslistada o Yahoo sin respuesta. | Revisa el símbolo en finance.yahoo.com; espera un minuto y repite. |
| `YFRateLimitError` / «Too Many Requests» | Muchas consultas seguidas. | Espera unos minutos; descarga todos los tickers en una sola llamada. |
| `KeyError: 'Adj Close'` | Se usó `auto_adjust=True`. | Usa `auto_adjust=False` o toma `Close` (que ya está ajustado). |
| El último día no aparece | `end` es exclusivo. | Suma un día a `end`. |
| NaN en algunas fechas | Calendarios distintos (p. ej., BMV y Madrid) o días sin datos. | `dropna()` antes de calcular rendimientos, y revisa cuántas filas pierdes. |
| La descarga de hoy no coincide con la de la semana pasada | Yahoo recalculó la serie ajustada tras un dividendo nuevo. | Trabaja con el CSV guardado. |

## 8. Equivalente en R (`quantmod`)

Las actividades se entregan en Python; esto es solo para quien venga de R. No se ejecuta en la integración
continua del repositorio (necesita conexión).

```r
library(quantmod)

activos <- c("WALMEX.MX", "GFNORTEO.MX", "FEMSAUBD.MX")
series  <- lapply(activos, function(s)
  getSymbols(s, src = "yahoo", from = "2024-01-01", to = "2026-12-01", auto.assign = FALSE))

ajustado  <- do.call(merge, lapply(series, Ad))   # Adj Close
observado <- do.call(merge, lapply(series, Cl))   # Close
colnames(ajustado) <- colnames(observado) <- activos

tail(ajustado)                                    # revisa la última fecha descargada
rend <- na.omit(diff(log(ajustado)))
round(apply(rend, 2, sd) * sqrt(252), 4)          # σ anual
```
