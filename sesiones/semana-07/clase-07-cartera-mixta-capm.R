# =============================================================================
#  Clase 7 · Cartera mixta en riesgo, CML y CAPM
#  —  VERSIÓN EN R
#
#  Semana 7 (14–18/12/2026) · Tema 10 · 90 min (incluye resolución de la Actividad 2)
#  Equivalente al cuaderno  clase-07-cartera-mixta-capm.ipynb
#
#  Este script es de APOYO para quien ya programa en R: sigue las mismas
#  secciones que el cuaderno de Python para que puedas compararlos.
#  Las actividades evaluables se entregan en Python, con código autocontenido
#  (sin la biblioteca del curso).
#
#  Cómo usarlo: ábrelo en RStudio y ejecútalo sección a sección (Ctrl+Enter),
#  o completo con  source("clase-07-cartera-mixta-capm.R").
#  Guía de equivalencias Python ↔ R:  r/README.md
#
#  Objetivos:
#   1. Construir carteras mixtas (activo libre de riesgo + activos con riesgo)
#      y la Recta del Mercado Capital.
#   2. Calcular la Cartera del Mercado (tangente) para distintas tasas libres
#      de riesgo.
#   3. Estimar betas y usar la Recta de Seguridad del Mercado (SML).
# =============================================================================


# ---- 0. Configuración --------------------------------------------------------
f <- Find(file.exists, file.path(c(".", "..", "../.."), "r", "mvdc", "cargar.R"))
source(if (is.null(f)) paste0("https://raw.githubusercontent.com/prof-rodolfo-medina/",
                              "modelizacion-derivados-carteras/main/r/mvdc/cargar.R")
       else f)
cargar_mvdc()


# ---- 1. Cartera del Mercado Capital (Teorema 1 del Tema 10) ------------------
#
#   w* = (m - μ_rf 1) C⁻¹ / ((m - μ_rf 1) C⁻¹ 1ᵀ)

m <- c(0.3, 0.2, 0.5)
C <- cov_from_corr(c(0.15, 0.02, 0.3),
                   rbind(c(1, -0.07, 0.02), c(-0.07, 1, 0.2), c(0.02, 0.2, 1)))
filas <- list()
for (rf in c(0.01, 0.02, 0.03)) {               # Ejemplo 1 y Ejercicio 1 del tema
  w <- tangency_weights(m, C, rf)
  st <- portfolio_stats(w, m, C)                # Python: mu_M, s_M = pf.portfolio_stats(...)
  filas[[length(filas) + 1]] <- data.frame("μ_rf" = rf, w1 = w[1], w2 = w[2], w3 = w[3],
                                           "μ_M" = st$mu, "σ_M" = st$sigma,
                                           Sharpe = (st$mu - rf) / st$sigma,
                                           check.names = FALSE)
}
round(do.call(rbind, filas), 5)                  # Python: pd.DataFrame(filas).round(5)


# ---- 2. CML y carteras mixtas ------------------------------------------------
# Python fija además los ejes con ax.set_xlim(0, 0.32) y ax.set_ylim(0, 0.6);
# plot_frontier() de R elige los límites a partir de los datos.
plot_frontier(m, C, mu_range = c(0.1, 0.55), mu_rf = 0.01, asset_labels = c("a1", "a2", "a3"),
              main = "Recta del Mercado Capital (mu_rf = 1 %)")

w <- tangency_weights(m, C, 0.01); st <- portfolio_stats(w, m, C)
for (wr in c(0.25, 0.5, 1.0, 1.5)) {
  p <- mixed_portfolio(wr, 0.01, st$mu, st$sigma)   # Python devuelve (σ, μ); R, list(sigma, mu)
  cat(sprintf("w_risky = %4.2f → (σ, μ) = (%.4f, %.4f)   %s\n", wr, p$sigma, p$mu,
              if (wr > 1) "(apalancada: w_rf < 0)" else ""))
}


# ---- 3. Beta y Recta de Seguridad del Mercado con datos simulados ------------
niveles <- cargar("mercado_simulado.csv")
R <- log_returns(niveles)
mu_M_hist <- mean(R[, "MERCADO"]) * 252          # Python: R["MERCADO"].mean() * 252
rf <- 0.03
res <- list()
for (k in c("AK1", "AK2", "AK3", "AK4")) {
  bk <- beta(R[, k], R[, "MERCADO"])            # beta() de mvdc (oculta base::beta)
  res[[k]] <- data.frame("β estimada" = bk, "μ histórica" = mean(R[, k]) * 252,
                         "μ según SML" = security_market_line(bk, mu_M_hist, rf),
                         check.names = FALSE)
}
tab <- do.call(rbind, res)                       # filas: activos (Python: set_index("activo"))
round(tab, 4)

op <- par(mfrow = c(1, 2))                       # Python: plt.subplots(1, 2)
plot(R[, "MERCADO"], R[, "AK3"], pch = 16, cex = 0.4, col = adjustcolor("steelblue", 0.4),
     xlab = "R_M", ylab = "R_AK3",
     main = sprintf("Regresión de AK3 sobre el mercado (beta aprox. %.2f)",
                    tab["AK3", "β estimada"]))
grid()
abline(lm(R[, "AK3"] ~ R[, "MERCADO"]), col = "firebrick", lwd = 2)   # recta de regresión
bb <- seq(-0.5, 1.6, length.out = 50)            # Python: np.linspace(-0.5, 1.6, 50)
plot(bb, security_market_line(bb, mu_M_hist, rf), type = "l", col = "steelblue", lwd = 2,
     ylim = range(c(security_market_line(bb, mu_M_hist, rf), tab[, "μ histórica"])),
     xlab = expression(beta), ylab = expression(mu * " anual"), main = "Recta de Seguridad del Mercado")
grid()
points(tab[, "β estimada"], tab[, "μ histórica"], pch = 19, col = "firebrick")
text(tab[, "β estimada"], tab[, "μ histórica"], rownames(tab), pos = 4, cex = 0.85)
legend("bottomright", c("SML", "activos"), col = c("steelblue", "firebrick"),
       lty = c(1, NA), pch = c(NA, 19), bty = "n")
par(op)

# Discusión. Los puntos no caen exactamente sobre la SML: ¿por qué? (ruido de
# estimación de la media en 2 años, riesgo no sistemático V(ε)...).
# La pendiente de lm() coincide con β = Cov(R_K, R_M) / σ²_M:
coef(lm(R[, "AK3"] ~ R[, "MERCADO"]))[2]         # Python: np.polyfit(R_M, R_K, 1)[0]


# ---- 4. Ejercicio en clase - Ejemplo 2 del Tema 10 ---------------------------
# Con μ_rf = 3 % y μ_M = 12 %, calcula μ_K para β = (0.65, 1, 1.2, -0.2, -0.6).
# Compara el último valor con el de los apuntes (ver docs/erratas-temario.md).

# Tu código aquí
# Pistas:
# - security_market_line() admite un vector de betas: c(0.65, 1, 1.2, -0.2, -0.6).
# - Los argumentos van en el orden (beta_k, mu_M, mu_rf), como en Python.


# ---- 5. Resolución de la Actividad 2 -----------------------------------------
# Se revisa en la sesión tras la fecha de entrega (14/12/2026): carga de datos,
# estadísticos, pesos de mínimo riesgo, frontera eficiente y análisis
# financiero según la rúbrica. Recuerda que la actividad se entrega en Python.
