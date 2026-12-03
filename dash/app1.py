from dash import (Dash, Input, Output, State, dash_table, dcc, html,
                  no_update)
from dash.dash_table import FormatTemplate
from dash.exceptions import PreventUpdate
from collections import OrderedDict
import base64
import io
import os
import traceback
import uuid
import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy.stats import mannwhitneyu

app = Dash(__name__, suppress_callback_exceptions=True)

# Paleta de colores Leadsales
NAVY = "#180E3E"
PURPLE = "#6B35FF"
LAVENDER = "#9D7BFF"
FONDO = "#F8F7FC"
BORDE = "#E6E0FA"
BLANCO = "#FFFFFF"
ROJO = "#E74C3C"
VERDE = "#10B981"
AMBAR = "#F59E0B"

# ---------------------------------------------------------------------
# Carga de artefactos del modelo (si existen en ../models o ./models)
# ---------------------------------------------------------------------

RUTA_BASE = os.path.dirname(os.path.abspath(__file__))

POSIBLES_MODELOS = [
    os.path.join(RUTA_BASE, "..", "models", "modelo_churn_30d.joblib"),
    os.path.join(RUTA_BASE, "models", "modelo_churn_30d.joblib"),
]
POSIBLES_DATOS_CORTE = [
    os.path.join(RUTA_BASE, "..", "datos", "base_cuenta_corte.csv"),
    os.path.join(RUTA_BASE, "datos", "base_cuenta_corte.csv"),
]

ARTEFACTO_MODELO = None
for ruta in POSIBLES_MODELOS:
    if os.path.exists(ruta):
        ARTEFACTO_MODELO = joblib.load(ruta)
        break

BASE_CORTE_DEFAULT = None
for ruta in POSIBLES_DATOS_CORTE:
    if os.path.exists(ruta):
        BASE_CORTE_DEFAULT = pd.read_csv(ruta)
        break

# Diagnóstico: qué contiene realmente el .joblib (se imprime al arrancar)
if ARTEFACTO_MODELO is not None:
    _contenido = (list(ARTEFACTO_MODELO.keys())
                  if isinstance(ARTEFACTO_MODELO, dict)
                  else type(ARTEFACTO_MODELO).__name__)
    print("Modelo cargado. Contenido del .joblib:", _contenido)

# La base por defecto solo sirve si trae las columnas que usa la pestaña 3
COLUMNAS_BASE_CORTE = {"account_id", "corte", "churn_30d", "monto_prev",
                       "pagos_prev", "dias_desde_ultimo_pago",
                       "prop_paid_prev"}
if (BASE_CORTE_DEFAULT is not None
        and not COLUMNAS_BASE_CORTE <= set(BASE_CORTE_DEFAULT.columns)):
    print("base_cuenta_corte.csv ignorada, le faltan columnas:",
          sorted(COLUMNAS_BASE_CORTE - set(BASE_CORTE_DEFAULT.columns)))
    BASE_CORTE_DEFAULT = None

# Estilos
ESTILO_PAGINA = {
    "display": "flex",
    "alignItems": "flex-start",
    "minHeight": "100vh",
    "backgroundColor": FONDO,
    "color": NAVY,
    "fontFamily": "Arial",
}

ESTILO_SIDEBAR = {
    "width": "280px",
    "flexShrink": "0",
    "backgroundColor": NAVY,
    "padding": "24px",
    "boxSizing": "border-box",
    "position": "sticky",
    "top": "0",
    "height": "100vh",
    "overflowY": "auto",
}

ESTILO_CONTENIDO = {
    "flex": "1",
    "minWidth": "0",
    "padding": "30px",
}

ESTILO_ETIQUETA = {
    "display": "block",
    "color": BLANCO,
    "fontWeight": "600",
    "marginTop": "20px",
    "marginBottom": "6px",
}

ESTILO_FILA = {
    "display": "flex",
    "gap": "20px",
    "marginBottom": "25px",
    "flexWrap": "wrap",
}

ESTILO_TARJETA = {
    "backgroundColor": BLANCO,
    "padding": "20px",
    "borderRadius": "12px",
    "border": f"1px solid {BORDE}",
    "boxShadow": "0 2px 8px rgba(24, 14, 62, 0.05)",
    "flex": "1",
    "minWidth": "180px",
}

ESTILO_UPLOAD = {
    "border": f"2px dashed {LAVENDER}",
    "borderRadius": "10px",
    "padding": "18px 10px",
    "textAlign": "center",
    "color": BLANCO,
    "cursor": "pointer",
}

ESTILO_BOTON = {
    "backgroundColor": PURPLE,
    "color": BLANCO,
    "border": "none",
    "borderRadius": "8px",
    "padding": "10px 14px",
    "fontWeight": "600",
    "cursor": "pointer",
    "width": "100%",
    "marginTop": "12px",
}

ESTILO_GRAFICA = dict(
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(255,255,255,1)",
    font=dict(color=NAVY),
    title_font=dict(color=NAVY, size=18),
    margin=dict(t=50, b=30, l=20, r=20),
)

ESTILO_AVISO = {
    "backgroundColor": "#FFF4E0",
    "color": "#A35E00",
    "padding": "10px 14px",
    "borderRadius": "6px",
    "fontSize": "13px",
    "marginBottom": "18px",
}

# ---------------------------------------------------------------------
# Datos y sesiones en memoria
# ---------------------------------------------------------------------
COLUMNAS_REQUERIDAS = [
    "account_id", "factura_id", "fecha_factura", "estado_factura",
    "moneda", "concepto", "cantidad", "monto_partida",
    "es_prorrateo", "descuento_factura",
]

PLANTILLA_CSV = (
    "account_id,factura_id,fecha_factura,mes,estado_factura,moneda,"
    "concepto,cantidad,monto_partida,es_prorrateo,subtotal_factura,"
    "descuento_factura,impuesto_factura,total_factura,pagado_factura\n"
    "WS-00001,FA-000001,2026-03-01,2026-03,paid,MXN,plan_base,1,"
    "1000.00,False,1000.00,0.0,0.0,1000.00,1000.00\n"
)

CACHE = OrderedDict()      # DataFrames subidos, por sesión
CACHE_ML = OrderedDict()   # base cuenta-corte puntuada, por sesión
MAX_SESIONES = 8


def guardar_datos(df, sesion_anterior=None):
    """Guarda el DataFrame en el servidor y regresa el id de sesión."""
    if sesion_anterior:
        CACHE.pop(sesion_anterior, None)
        CACHE_ML.pop(sesion_anterior, None)
    sesion = uuid.uuid4().hex
    CACHE[sesion] = df
    while len(CACHE) > MAX_SESIONES:
        CACHE.popitem(last=False)
    return sesion


def leer_csv(raw):
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            texto = raw.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    df = pd.read_csv(io.StringIO(texto))
    if df.shape[1] == 1 and ";" in str(df.columns[0]):
        df = pd.read_csv(io.StringIO(texto), sep=";")
    return df


def preparar_datos(df):
    df.columns = [str(c).strip() for c in df.columns]
    faltantes = [c for c in COLUMNAS_REQUERIDAS if c not in df.columns]
    if faltantes:
        raise ValueError("Faltan columnas: " + ", ".join(faltantes))

    df = df.copy()
    df["fecha_factura"] = pd.to_datetime(
        df["fecha_factura"], errors="coerce").dt.normalize()
    for c in ("cantidad", "monto_partida", "descuento_factura"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["descuento_factura"] = df["descuento_factura"].fillna(0)

    antes = len(df)
    df = df.dropna(subset=[
        "account_id", "factura_id", "fecha_factura", "estado_factura",
        "moneda", "concepto", "cantidad", "monto_partida",
    ])
    if df.empty:
        raise ValueError("El archivo no tiene filas válidas "
                         "(revisa fechas, montos y cantidades).")

    for c in ("account_id", "factura_id", "estado_factura",
              "moneda", "concepto"):
        df[c] = df[c].astype(str).str.strip()

    df["es_prorrateo"] = (
        df["es_prorrateo"].astype(str).str.strip().str.lower()
        .isin(["true", "1", "si", "sí", "yes", "verdadero"])
    )
    return df, antes - len(df)


# ---------------------------------------------------------------------
# Ingeniería de características (replica la tabla cuenta-corte del notebook)
# ---------------------------------------------------------------------
def construir_base_corte_desde_partidas(df):
    """Construye la base cuenta-corte desde el CSV de partidas.

    NO aplica el modelo: la predicción se hace aparte en predecir_churn(),
    para que un fallo del modelo no tumbe toda la pestaña.
    """
    facturas = (
        df.groupby(["account_id", "factura_id", "fecha_factura",
                    "estado_factura", "moneda"], as_index=False)
        .agg(
            monto_total=("monto_partida", "sum"),
            tiene_prorrateo=("es_prorrateo", "max"),
            descuento=("descuento_factura", "max"),
            concepto_top=("concepto", lambda s: s.value_counts().index[0]),
        )
    )
    facturas["es_paid"] = (facturas["estado_factura"] == "paid").astype(int)
    pagadas = facturas[facturas["es_paid"] == 1].copy()
    if pagadas.empty:
        return pd.DataFrame()

    fecha_min = facturas["fecha_factura"].min()
    fecha_max = facturas["fecha_factura"].max()
    cortes = pd.date_range(fecha_min + pd.Timedelta(days=30), fecha_max,
                           freq="30D")
    if len(cortes) == 0:
        cortes = [fecha_max]

    registros = []
    for corte in cortes:
        hist = facturas[facturas["fecha_factura"] <= corte]
        hist_paid = pagadas[pagadas["fecha_factura"] <= corte]
        fut_paid = pagadas[
            (pagadas["fecha_factura"] > corte) &
            (pagadas["fecha_factura"] <= corte + pd.Timedelta(days=30))
        ]
        cuentas_fut = set(fut_paid["account_id"].unique())

        # Cuentas activas (con al menos 1 pago previo)
        cuentas_activas = hist_paid["account_id"].unique()
        if len(cuentas_activas) == 0:
            continue

        agg_paid = hist_paid.groupby("account_id").agg(
            pagos_prev=("factura_id", "nunique"),
            monto_prev=("monto_total", "sum"),
            ultimo_pago=("fecha_factura", "max"),
            prop_prorrateo_prev=("tiene_prorrateo", "mean"),
            tuvo_descuento_prev=("descuento", lambda s: int((s > 0).any())),
            moneda_principal=("moneda", lambda s: s.value_counts().index[0]),
            concepto_principal=("concepto_top",
                                lambda s: s.value_counts().index[0]),
        )
        agg_all = hist.groupby("account_id").agg(
            prop_paid_prev=("es_paid", "mean"),
        )
        res = agg_paid.join(agg_all).reset_index()
        res["corte"] = corte
        res["dias_desde_ultimo_pago"] = (corte - res["ultimo_pago"]).dt.days
        res["racha_meses_pagados"] = np.clip(res["pagos_prev"], 1, 12)
        res["churn_30d"] = (~res["account_id"].isin(cuentas_fut)).astype(int)
        res["es_ultimo_corte"] = int(corte == cortes[-1])
        registros.append(res)

    if not registros:
        return pd.DataFrame()

    return pd.concat(registros, ignore_index=True)


def heuristica_churn(df):
    """Aproximación para cuando el modelo no está o falla."""
    return 1 / (1 + np.exp(-(0.06 * (df["dias_desde_ultimo_pago"] - 25)
                             - 0.15 * df["pagos_prev"]
                             + 1.5 * (1 - df["prop_paid_prev"]))))


def _extraer_modelo(art):
    """Obtiene (modelo, columnas de entrada) del .joblib sin asumir nombres.

    Busca el objeto con predict_proba dentro del artefacto y averigua las
    columnas que espera con feature_names_in_ (o, si no, con las listas
    guardadas en el diccionario).
    """
    modelo = None
    if isinstance(art, dict):
        for clave in ("pipeline", "pipe", "modelo", "model", "clf",
                      "estimator"):
            if hasattr(art.get(clave), "predict_proba"):
                modelo = art[clave]
                break
        if modelo is None:
            for valor in art.values():
                if hasattr(valor, "predict_proba"):
                    modelo = valor
                    break
    elif hasattr(art, "predict_proba"):
        modelo = art
    if modelo is None:
        contenido = list(art) if isinstance(art, dict) else type(art).__name__
        raise ValueError("el .joblib no contiene un modelo con predict_proba "
                         f"(contenido: {contenido})")

    cols = list(getattr(modelo, "feature_names_in_", []))
    if not cols and isinstance(art, dict):
        for claves in (("cols_num", "cols_cat"), ("num_cols", "cat_cols"),
                       ("features",), ("columnas",), ("feature_cols",)):
            cols = [c for k in claves for c in (art.get(k) or [])]
            if cols:
                break
    if not cols:
        raise ValueError("no se pudo saber qué columnas espera el modelo")
    return modelo, cols


def predecir_churn(df):
    """Probabilidad de churn a 30 días. Regresa (probabilidades, aviso).

    - No asume cómo se guardó el .joblib: descubre el modelo y sus columnas.
    - Si faltan columnas, las rellena con 0 y lo avisa.
    - Si algo falla, usa la heurística y dice por qué, en lugar de dejar la
      pantalla vacía.
    """
    if ARTEFACTO_MODELO is None:
        return (heuristica_churn(df).to_numpy(),
                "No se encontró models/modelo_churn_30d.joblib: "
                "se usa una aproximación.")
    try:
        modelo, cols = _extraer_modelo(ARTEFACTO_MODELO)
    except Exception as e:
        return (heuristica_churn(df).to_numpy(),
                f"No se pudo usar el modelo: {e}. Se usa una aproximación.")

    X = df.copy()
    faltantes = [c for c in cols if c not in X.columns]
    for c in faltantes:
        X[c] = 0
    aviso = (
        f"El modelo espera columnas que el tablero no calcula "
        f"({', '.join(faltantes)}): se rellenaron con 0."
        if faltantes else None
    )
    try:
        clases = list(getattr(modelo, "classes_", [0, 1]))
        idx = clases.index(1) if 1 in clases else 1
        return modelo.predict_proba(X[cols])[:, idx], aviso
    except Exception as e:
        return (heuristica_churn(df).to_numpy(),
                f"El modelo falló ({type(e).__name__}: {str(e)[:120]}). "
                "Se usa una aproximación.")


def obtener_base_corte(sesion, datos):
    """Construye y puntúa la base cuenta-corte una sola vez por archivo."""
    if sesion not in CACHE_ML:
        base = construir_base_corte_desde_partidas(datos)
        aviso = None
        if not base.empty:
            base["prob_churn_30d"], aviso = predecir_churn(base)
        CACHE_ML[sesion] = (base, aviso)
        while len(CACHE_ML) > MAX_SESIONES:
            CACHE_ML.popitem(last=False)
    return CACHE_ML[sesion]


OPCIONES_PRORRATEO = [
    {"label": "Todas las partidas", "value": "todas"},
    {"label": "Solo prorrateos", "value": "si"},
    {"label": "Sin prorrateos", "value": "no"},
]

OPCIONES_DESCUENTO = [
    {"label": "Todas las facturas", "value": "todas"},
    {"label": "Con descuento", "value": "con"},
    {"label": "Sin descuento", "value": "sin"},
]

OPCIONES_CEROS = [
    {"label": "Mostrar partidas en $0", "value": "mostrar"},
    {"label": "Ocultar partidas en $0", "value": "ocultar"},
]


def tarjeta(titulo, id_valor, subtitulo=None):
    elementos = [
        html.P(titulo, style={"fontWeight": "600", "color": NAVY,
                              "margin": "0"}),
        html.H2(id=id_valor, style={"color": PURPLE, "fontWeight": "700",
                                    "margin": "8px 0 0 0"}),
    ]
    if subtitulo:
        elementos.append(html.P(subtitulo, style={
            "fontSize": "12px", "color": "#68778D", "margin": "4px 0 0 0"}))
    return html.Div(elementos, style=ESTILO_TARJETA)


def filtro(etiqueta, componente):
    return html.Div([
        html.Label(etiqueta, style=ESTILO_ETIQUETA),
        componente,
    ])


# Tablas de cobranza
COLUMNAS_TABLA = [
    {"name": "Cuenta", "id": "account_id"},
    {"name": "Moneda", "id": "moneda"},
    {"name": "Facturas", "id": "Facturas", "type": "numeric"},
    {"name": "Partidas", "id": "Partidas", "type": "numeric"},
    {"name": "Monto Total", "id": "Monto_Total", "type": "numeric",
     "format": FormatTemplate.money(2)},
    {"name": "Última Factura", "id": "Ultima_Factura"},
]

# Tabla de cuentas en riesgo (Modelo ML)
COLUMNAS_TABLA_ML = [
    {"name": "Cuenta", "id": "account_id"},
    {"name": "Moneda", "id": "moneda_principal"},
    {"name": "Concepto Principal", "id": "concepto_principal"},
    {"name": "Pagos Previos", "id": "pagos_prev", "type": "numeric"},
    {"name": "Días sin pago", "id": "dias_desde_ultimo_pago",
     "type": "numeric"},
    {"name": "Monto Histórico", "id": "monto_prev", "type": "numeric",
     "format": FormatTemplate.money(2)},
    {"name": "Prob. Churn 30d", "id": "prob_pct"},
    {"name": "Nivel de Riesgo", "id": "nivel_riesgo"},
]


def tabla(id_tabla, columnas=COLUMNAS_TABLA):
    return dash_table.DataTable(
        id=id_tabla,
        columns=columnas,
        data=[],
        page_size=10,
        sort_action="native",
        style_header={"backgroundColor": NAVY, "color": BLANCO,
                      "fontWeight": "600", "border": "none"},
        style_cell={"fontFamily": "Arial", "padding": "8px",
                    "textAlign": "left", "border": f"1px solid {BORDE}"},
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": FONDO},
            {"if": {"filter_query": '{nivel_riesgo} = "Alto"'},
             "backgroundColor": "#FEE2E2", "color": "#991B1B",
             "fontWeight": "600"},
            {"if": {"filter_query": '{nivel_riesgo} = "Medio"'},
             "backgroundColor": "#FEF3C7", "color": "#92400E"},
        ],
    )


def resumen_cuentas(df):
    resumen = (
        df.groupby(["account_id", "moneda"], as_index=False)
        .agg(
            Facturas=("factura_id", "nunique"),
            Partidas=("concepto", "count"),
            Monto_Total=("monto_partida", "sum"),
            Ultima_Factura=("fecha_factura", "max"),
        )
        .sort_values("Monto_Total", ascending=False)
        .head(50)
    )
    resumen["Monto_Total"] = resumen["Monto_Total"].round(2)
    resumen["Ultima_Factura"] = resumen["Ultima_Factura"].dt.strftime(
        "%Y-%m-%d")
    return resumen.to_dict("records")


def etiqueta_mes(i):
    return f"{i // 12}-{i % 12 + 1:02d}"


def calcular_churn(datos):
    facturas = datos.drop_duplicates("factura_id")[
        ["account_id", "fecha_factura"]].copy()
    facturas["mes_i"] = (facturas["fecha_factura"].dt.year * 12
                         + facturas["fecha_factura"].dt.month - 1)
    por_cuenta = facturas.groupby("account_id")["mes_i"].agg(
        primero="min", ultimo="max")
    mes_ini, mes_fin = facturas["mes_i"].min(), facturas["mes_i"].max()
    if mes_fin == mes_ini:
        return None
    meses = range(mes_ini, mes_fin + 1)

    activas = (facturas.groupby("mes_i")["account_id"].nunique()
               .reindex(meses, fill_value=0))
    nuevas = (por_cuenta[por_cuenta["primero"] > mes_ini]
              .groupby("primero").size().reindex(meses, fill_value=0))
    bajas = (por_cuenta[por_cuenta["ultimo"] < mes_fin]
             .assign(mes_baja=lambda t: t["ultimo"] + 1)
             .groupby("mes_baja").size().reindex(meses, fill_value=0))

    cohorte = facturas.merge(por_cuenta["primero"], left_on="account_id",
                             right_index=True)
    cohorte["n"] = cohorte["mes_i"] - cohorte["primero"]
    tabla_coh = cohorte.pivot_table(index="primero", columns="n",
                                    values="account_id", aggfunc="nunique")
    retencion = tabla_coh.div(tabla_coh[0], axis=0)

    return {
        "etiquetas": [etiqueta_mes(m) for m in meses],
        "activas": activas, "nuevas": nuevas, "bajas": bajas,
        "retencion": retencion,
    }


def vista_cobranza():
    return [
        html.Div(id="aviso-vacio"),
        html.Div([
            tarjeta("Ingresos (partidas)", "kpi-ingresos"),
            tarjeta("Cantidad", "kpi-cantidad"),
            tarjeta("Monto promedio", "kpi-promedio"),
            tarjeta("Días con cobro", "kpi-dias"),
        ], style=ESTILO_FILA),

        html.Div(dcc.Graph(id="grafica-dia"),
                 style={**ESTILO_TARJETA, "marginBottom": "25px"}),

        html.Div([
            html.Div(dcc.Graph(id="grafica-concepto"), style=ESTILO_TARJETA),
            html.Div(dcc.Graph(id="grafica-estado"), style=ESTILO_TARJETA),
        ], style=ESTILO_FILA),

        html.H3("Top Cuentas por Monto Facturado", style={"color": NAVY}),
        dcc.Tabs(
            colors={"border": BORDE, "primary": PURPLE, "background": FONDO},
            children=[
                dcc.Tab(label="Todas las cuentas",
                        children=tabla("tabla-todas")),
                dcc.Tab(label="Pagadas (paid)",
                        children=tabla("tabla-pagadas")),
                dcc.Tab(label="En riesgo (open / uncollectible)",
                        children=tabla("tabla-riesgo")),
            ],
        ),
    ]


def vista_churn():
    return [
        html.P(
            "Esta vista usa todo el archivo y no cambia con los filtros. "
            "Una cuenta se considera dada de baja cuando ya no vuelve a "
            "tener facturas.",
            style={"color": "#68778D", "marginTop": "0"}),
        html.Div(id="churn-aviso"),
        html.Div([
            tarjeta("Cuentas activas (último mes)", "churn-kpi-activas"),
            tarjeta("Cambio vs. el mes con más cuentas",
                    "churn-kpi-variacion"),
            tarjeta("Bajas por mes (promedio)", "churn-kpi-bajas"),
            tarjeta("Churn mensual (aprox.)", "churn-kpi-tasa"),
        ], style=ESTILO_FILA),

        html.Div([
            html.Div(dcc.Graph(id="grafica-activas"), style=ESTILO_TARJETA),
            html.Div(dcc.Graph(id="grafica-nuevas-bajas"),
                     style=ESTILO_TARJETA),
        ], style=ESTILO_FILA),

        html.Div(dcc.Graph(id="grafica-cohorte"),
                 style={**ESTILO_TARJETA, "marginBottom": "25px"}),
    ]


def vista_prediccion():
    """Pestaña 3: Modelo Predictivo de Churn (30 días), Contrastes e Inferencia."""
    estado_modelo = (
        "Modelo cargado: Regresión Logística Balanceada (mod30)"
        if ARTEFACTO_MODELO is not None
        else "Aviso: archivo models/modelo_churn_30d.joblib no encontrado "
             "(usando aproximación)."
    )
    contenido = [
        # Aviso del modelo (lo llena el callback solo cuando hace falta)
        html.Div(id="ml-aviso"),

        html.Div([
            html.Span(estado_modelo, style={
                "backgroundColor": "#EDE9FE", "color": PURPLE,
                "padding": "6px 12px", "borderRadius": "6px",
                "fontSize": "13px", "fontWeight": "600"
            })
        ], style={"marginBottom": "18px"}),

        # KPIs del Modelo Predictivo
        html.Div([
            tarjeta("Cuentas activas evaluadas", "ml-kpi-evaluadas",
                    "En el último corte de 30 días"),
            tarjeta("Cuentas en Riesgo Alto", "ml-kpi-alto-riesgo",
                    "Probabilidad de churn ≥ 60%"),
            tarjeta("Monto histórico en riesgo", "ml-kpi-monto-riesgo",
                    "Suma acumulada de cuentas críticas"),
            tarjeta("Probabilidad promedio", "ml-kpi-prob-media",
                    "Riesgo medio de la cartera activa"),
        ], style=ESTILO_FILA),

        # Simulador interactivo + gráfica de contraste
        html.Div([
            # Columna izquierda: simulador
            html.Div([
                html.H3("Simulador de Riesgo de Churn (30 días)",
                        style={"color": NAVY, "marginTop": "0"}),
                html.P("Ajusta las variables operativas de una cuenta para "
                       "simular su probabilidad de abandono:",
                       style={"fontSize": "13px", "color": "#68778D"}),

                html.Label("Días desde el último pago:",
                           style={"fontWeight": "600", "fontSize": "13px"}),
                dcc.Slider(id="sim-dias", min=0, max=90, step=1, value=15,
                           marks={0: "0d", 15: "15d", 30: "30d",
                                  60: "60d", 90: "90d"}),

                html.Label("Pagos previos realizados:",
                           style={"fontWeight": "600", "fontSize": "13px",
                                  "marginTop": "10px", "display": "block"}),
                dcc.Slider(id="sim-pagos", min=1, max=24, step=1, value=4,
                           marks={1: "1", 6: "6", 12: "12", 18: "18",
                                  24: "24"}),

                html.Label("Proporción de facturas pagadas (0 a 1):",
                           style={"fontWeight": "600", "fontSize": "13px",
                                  "marginTop": "10px", "display": "block"}),
                dcc.Slider(id="sim-prop-paid", min=0.0, max=1.0, step=0.05,
                           value=1.0,
                           marks={0: "0%", 0.5: "50%", 1: "100%"}),

                html.Div([
                    html.Div([
                        html.Label("Monto acumulado ($):",
                                   style={"fontWeight": "600",
                                          "fontSize": "13px"}),
                        dcc.Input(id="sim-monto", type="number", value=4500,
                                  min=0, step=100,
                                  style={"width": "100%", "padding": "6px",
                                         "borderRadius": "6px",
                                         "border": f"1px solid {BORDE}"}),
                    ], style={"flex": "1"}),

                    html.Div([
                        html.Label("Moneda:", style={"fontWeight": "600",
                                                     "fontSize": "13px"}),
                        dcc.Dropdown(id="sim-moneda",
                                     options=["MXN", "USD"], value="MXN",
                                     clearable=False),
                    ], style={"flex": "1"}),

                    html.Div([
                        html.Label("Tuvo descuento:",
                                   style={"fontWeight": "600",
                                          "fontSize": "13px"}),
                        dcc.Dropdown(id="sim-descuento",
                                     options=[{"label": "No", "value": 0},
                                              {"label": "Sí", "value": 1}],
                                     value=0, clearable=False),
                    ], style={"flex": "1"}),
                ], style={"display": "flex", "gap": "12px",
                          "marginTop": "14px"}),

                html.Div(id="sim-resultado", style={
                    "marginTop": "20px", "padding": "16px",
                    "borderRadius": "10px", "backgroundColor": FONDO,
                    "border": f"1px solid {BORDE}", "textAlign": "center"
                }),
            ], style={**ESTILO_TARJETA, "flex": "1.1"}),

            # Columna derecha: contraste de hipótesis
            html.Div([
                html.H3("Validación Estadística (Contraste Mann-Whitney U)",
                        style={"color": NAVY, "marginTop": "0"}),
                html.Div([
                    html.Label("Variable a contrastar (Churn vs. Retenida):",
                               style={"fontWeight": "600",
                                      "fontSize": "13px"}),
                    dcc.Dropdown(
                        id="ml-var-contraste",
                        options=[
                            {"label": "Días desde el último pago",
                             "value": "dias_desde_ultimo_pago"},
                            {"label": "Número de pagos previos",
                             "value": "pagos_prev"},
                            {"label": "Proporción de facturas pagadas",
                             "value": "prop_paid_prev"},
                            {"label": "Monto histórico pagado",
                             "value": "monto_prev"},
                        ],
                        value="dias_desde_ultimo_pago",
                        clearable=False,
                    ),
                ], style={"marginBottom": "10px"}),
                html.Div(id="ml-texto-hipotesis",
                         style={"fontSize": "13px", "color": "#475569",
                                "marginBottom": "8px"}),
                dcc.Graph(id="grafica-contraste-ml"),
            ], style={**ESTILO_TARJETA, "flex": "1.2"}),
        ], style=ESTILO_FILA),

        # Distribución de riesgo y tabla prioritaria
        html.Div([
            html.Div(dcc.Graph(id="grafica-dist-riesgo"),
                     style=ESTILO_TARJETA),
        ], style={"marginBottom": "25px"}),

        html.H3("Top 50 Cuentas Activas Ordenadas por Riesgo de Churn "
                "(30 días)", style={"color": NAVY}),
        tabla("tabla-riesgo-ml", COLUMNAS_TABLA_ML),
    ]
    # El cálculo tarda unos segundos la primera vez: se muestra un indicador
    return [dcc.Loading(type="circle", color=PURPLE, children=contenido)]


# Layout principal
app.layout = html.Div([
    dcc.Store(id="almacen-sesion", storage_type="memory"),
    dcc.Download(id="descarga-plantilla"),

    # Barra lateral
    html.Div([
        html.H2("Datos", style={"color": BLANCO, "marginTop": "0"}),
        dcc.Upload(
            id="subir-csv",
            children=html.Div([
                "Arrastra tu CSV aquí o ",
                html.A("selecciónalo",
                       style={"color": LAVENDER, "fontWeight": "600",
                              "textDecoration": "underline"}),
            ]),
            style=ESTILO_UPLOAD,
            multiple=False,
            max_size=50 * 1024 * 1024,
        ),
        html.Div(id="mensaje-carga",
                 style={"color": BLANCO, "fontSize": "13px",
                        "marginTop": "10px"}),
        html.Button("Descargar plantilla CSV", id="boton-plantilla",
                    n_clicks=0, style=ESTILO_BOTON),

        html.H2("Filtros (Cobranza)",
                style={"color": BLANCO, "marginTop": "30px"}),
        filtro("Estado de Factura", dcc.Dropdown(
            id="filtro-estado", options=[], value=[], multi=True)),
        filtro("Moneda", dcc.Dropdown(
            id="filtro-moneda", options=[], value=[], multi=True)),
        filtro("Concepto", dcc.Dropdown(
            id="filtro-concepto", options=[], value=[], multi=True)),
        filtro("Cuenta (vacío = todas)", dcc.Dropdown(
            id="filtro-cuenta", options=[], value=[], multi=True,
            placeholder="Buscar cuenta...")),
        filtro("Prorrateo", dcc.Dropdown(
            id="filtro-prorrateo", options=OPCIONES_PRORRATEO,
            value="todas", clearable=False)),
        filtro("Descuento", dcc.Dropdown(
            id="filtro-descuento", options=OPCIONES_DESCUENTO,
            value="todas", clearable=False)),
        filtro("Partidas en $0", dcc.Dropdown(
            id="filtro-ceros", options=OPCIONES_CEROS,
            value="mostrar", clearable=False)),
        filtro("Periodo", dcc.DatePickerRange(
            id="filtro-periodo", display_format="DD/MM/YYYY")),
    ], style=ESTILO_SIDEBAR),

    # Contenido principal
    html.Div([
        html.H1("Dashboard de Control Cobros, Churn y Predicción",
                style={"color": NAVY, "marginTop": "0"}),

        html.Div(id="bienvenida", children=[
            html.H3("Sube tu archivo para ver el dashboard",
                    style={"color": NAVY, "marginTop": "0"}),
            html.P("Usa el cuadro «Datos» de la barra lateral para subir "
                   "cobros_partidas.csv. Al cargarlo se activarán las "
                   "vistas de Cobranza, Churn histórico y el Modelo "
                   "Predictivo a 30 días."),
            html.P("Columnas necesarias:",
                   style={"fontWeight": "600", "marginBottom": "4px"}),
            html.Code(", ".join(COLUMNAS_REQUERIDAS)),
        ], style={**ESTILO_TARJETA, "display": "block"}),

        html.Div(id="contenido-dashboard", style={"display": "none"},
                 children=[
            html.P(id="subtitulo-datos", style={"color": "#68778D"}),
            dcc.Tabs(
                id="vista",
                value="cobranza",
                colors={"border": BORDE, "primary": PURPLE,
                        "background": FONDO},
                style={"marginBottom": "24px"},
                children=[
                    dcc.Tab(label="1. Cobranza", value="cobranza",
                            children=html.Div(
                                vista_cobranza(),
                                style={"paddingTop": "24px"})),
                    dcc.Tab(label="2. Churn Histórico", value="churn",
                            children=html.Div(
                                vista_churn(),
                                style={"paddingTop": "24px"})),
                    dcc.Tab(label="3. Riesgo & Predicción (ML)",
                            value="prediccion",
                            children=html.Div(
                                vista_prediccion(),
                                style={"paddingTop": "24px"})),
                ],
            ),
        ]),
    ], style=ESTILO_CONTENIDO),
], style=ESTILO_PAGINA)


# ---------------------------------------------------------------------
# Callback 1: Cargar CSV y preparar filtros
# ---------------------------------------------------------------------
@app.callback(
    Output("almacen-sesion", "data"),
    Output("mensaje-carga", "children"),
    Output("filtro-estado", "options"),
    Output("filtro-estado", "value"),
    Output("filtro-moneda", "options"),
    Output("filtro-moneda", "value"),
    Output("filtro-concepto", "options"),
    Output("filtro-concepto", "value"),
    Output("filtro-cuenta", "options"),
    Output("filtro-cuenta", "value"),
    Output("filtro-periodo", "min_date_allowed"),
    Output("filtro-periodo", "max_date_allowed"),
    Output("filtro-periodo", "start_date"),
    Output("filtro-periodo", "end_date"),
    Output("contenido-dashboard", "style"),
    Output("bienvenida", "style"),
    Output("subtitulo-datos", "children"),
    Input("subir-csv", "contents"),
    State("subir-csv", "filename"),
    State("almacen-sesion", "data"),
    prevent_initial_call=True,
)
def cargar_csv(contenido, nombre, sesion_anterior):
    if contenido is None:
        raise PreventUpdate

    def error(texto):
        return (no_update, html.Span(texto, style={"color": "#FFB4B4"}),
                *([no_update] * 15))

    try:
        _, codificado = contenido.split(",", 1)
        raw = base64.b64decode(codificado)
        df = leer_csv(raw)
        df, descartadas = preparar_datos(df)
    except pd.errors.EmptyDataError:
        return error(f"{nombre}: el archivo está vacío.")
    except ValueError as e:
        return error(f"{nombre}: {e}")
    except Exception:
        return error(f"{nombre}: no se pudo leer como CSV.")

    sesion = guardar_datos(df, sesion_anterior)

    estados = sorted(df["estado_factura"].unique())
    monedas = sorted(df["moneda"].unique())
    conceptos = sorted(df["concepto"].unique())
    cuentas = sorted(df["account_id"].unique())
    fecha_min = df["fecha_factura"].min().date()
    fecha_max = df["fecha_factura"].max().date()
    monedas_iniciales = ["MXN"] if "MXN" in monedas else monedas[:1]

    texto = f"{nombre}: {len(df):,} partidas cargadas."
    if descartadas:
        texto += f" ({descartadas:,} filas descartadas)."

    return (
        sesion, texto,
        estados, estados,
        monedas, monedas_iniciales,
        conceptos, conceptos,
        cuentas, [],
        fecha_min, fecha_max, fecha_min, fecha_max,
        {"display": "block"},
        {"display": "none"},
        f"Datos del {fecha_min:%d-%b-%Y} al {fecha_max:%d-%b-%Y}",
    )


# ---------------------------------------------------------------------
# Callback 2: Cobranza
# ---------------------------------------------------------------------
@app.callback(
    Output("kpi-ingresos", "children"),
    Output("kpi-cantidad", "children"),
    Output("kpi-promedio", "children"),
    Output("kpi-dias", "children"),
    Output("grafica-dia", "figure"),
    Output("grafica-concepto", "figure"),
    Output("grafica-estado", "figure"),
    Output("tabla-todas", "data"),
    Output("tabla-pagadas", "data"),
    Output("tabla-riesgo", "data"),
    Output("aviso-vacio", "children"),
    Input("almacen-sesion", "data"),
    Input("filtro-estado", "value"),
    Input("filtro-moneda", "value"),
    Input("filtro-concepto", "value"),
    Input("filtro-cuenta", "value"),
    Input("filtro-prorrateo", "value"),
    Input("filtro-descuento", "value"),
    Input("filtro-ceros", "value"),
    Input("filtro-periodo", "start_date"),
    Input("filtro-periodo", "end_date"),
)
def actualizar(sesion, estados, monedas, conceptos, cuentas, prorrateo,
               descuento, ceros, inicio, fin):

    def vacio(titulo, aviso=None):
        fig = px.scatter(title=titulo)
        return "—", "—", "—", "—", fig, fig, fig, [], [], [], aviso

    if not sesion:
        return vacio("Sube un archivo CSV para ver el dashboard")

    datos = CACHE.get(sesion)
    if datos is None:
        return vacio("Sin datos", html.Div("Vuelve a subir el archivo."))

    estados = estados or []
    monedas = monedas or []
    conceptos = conceptos or []
    inicio = pd.to_datetime(inicio) if inicio else datos["fecha_factura"].min()
    fin = pd.to_datetime(fin) if fin else datos["fecha_factura"].max()

    mascara = (
        datos["estado_factura"].isin(estados)
        & datos["moneda"].isin(monedas)
        & datos["concepto"].isin(conceptos)
        & datos["fecha_factura"].between(inicio, fin)
    )
    if cuentas:
        mascara &= datos["account_id"].isin(cuentas)
    if prorrateo == "si":
        mascara &= datos["es_prorrateo"]
    elif prorrateo == "no":
        mascara &= ~datos["es_prorrateo"]
    if descuento == "con":
        mascara &= datos["descuento_factura"] > 0
    elif descuento == "sin":
        mascara &= datos["descuento_factura"] == 0
    if ceros == "ocultar":
        mascara &= datos["monto_partida"] != 0

    filtrados = datos[mascara]
    if filtrados.empty:
        return vacio("Sin datos para los filtros seleccionados",
                     html.Div("No hay datos con esos filtros.",
                              style={"backgroundColor": "#FFF4E0",
                                     "color": "#A35E00",
                                     "padding": "12px 16px",
                                     "borderRadius": "6px",
                                     "marginBottom": "16px"}))

    ingresos = filtrados["monto_partida"].sum()
    cantidad = int(filtrados["cantidad"].sum())
    promedio = ingresos / len(filtrados)
    dias = filtrados["fecha_factura"].nunique()

    por_dia = filtrados.groupby("fecha_factura", as_index=False)[
        "monto_partida"].sum()
    fig_dia = px.line(por_dia, x="fecha_factura", y="monto_partida",
                      title="Ingresos por día",
                      labels={"fecha_factura": "Fecha",
                              "monto_partida": "Monto"},
                      color_discrete_sequence=[PURPLE])
    fig_dia.update_traces(line=dict(width=3))

    por_concepto = filtrados.groupby("concepto", as_index=False)[
        "monto_partida"].sum()
    fig_concepto = px.bar(por_concepto, x="concepto", y="monto_partida",
                          title="Ingresos por concepto",
                          labels={"concepto": "Concepto",
                                  "monto_partida": "Monto"},
                          color_discrete_sequence=[PURPLE])

    por_estado = filtrados.groupby("estado_factura", as_index=False)[
        "monto_partida"].sum()
    fig_estado = px.bar(por_estado, x="estado_factura", y="monto_partida",
                        title="Ingresos por estado",
                        color="estado_factura",
                        color_discrete_map={"paid": PURPLE,
                                            "open": LAVENDER,
                                            "uncollectible": ROJO,
                                            "void": "#94A3B8"})

    for f in (fig_dia, fig_concepto, fig_estado):
        f.update_layout(**ESTILO_GRAFICA)
    fig_estado.update_layout(showlegend=False)

    pagadas = filtrados[filtrados["estado_factura"] == "paid"]
    riesgo = filtrados[filtrados["estado_factura"].isin(
        ["open", "uncollectible"])]

    return (
        f"${ingresos:,.0f}", f"{cantidad:,}", f"${promedio:,.0f}", f"{dias}",
        fig_dia, fig_concepto, fig_estado,
        resumen_cuentas(filtrados), resumen_cuentas(pagadas),
        resumen_cuentas(riesgo),
        None,
    )


# ---------------------------------------------------------------------
# Callback 3: Churn Histórico
# ---------------------------------------------------------------------
@app.callback(
    Output("churn-kpi-activas", "children"),
    Output("churn-kpi-variacion", "children"),
    Output("churn-kpi-bajas", "children"),
    Output("churn-kpi-tasa", "children"),
    Output("grafica-activas", "figure"),
    Output("grafica-nuevas-bajas", "figure"),
    Output("grafica-cohorte", "figure"),
    Output("churn-aviso", "children"),
    Input("almacen-sesion", "data"),
)
def actualizar_churn(sesion):
    def vacio(titulo, aviso=None):
        fig = px.scatter(title=titulo)
        return "—", "—", "—", "—", fig, fig, fig, aviso

    datos = CACHE.get(sesion) if sesion else None
    if datos is None:
        return vacio("Sube un archivo CSV")

    churn = calcular_churn(datos)
    if churn is None:
        return vacio("Sin datos suficientes",
                     html.Div("Se necesitan al menos 2 meses de datos."))

    etiquetas = churn["etiquetas"]
    activas, nuevas, bajas = churn["activas"], churn["nuevas"], churn["bajas"]
    retencion = churn["retencion"]

    ultimo = int(activas.iloc[-1])
    variacion = ultimo / activas.max() - 1
    bajas_prom = bajas.iloc[1:].mean()
    tasa = (bajas.iloc[1:].values / activas.iloc[:-1].values).mean()

    fig_activas = px.line(x=etiquetas, y=activas.values, markers=True,
                          title="Cuentas activas por mes",
                          labels={"x": "Mes", "y": "Cuentas"},
                          color_discrete_sequence=[PURPLE])
    fig_activas.update_traces(line=dict(width=3))

    fig_nb = go.Figure()
    fig_nb.add_bar(x=etiquetas, y=nuevas.values, name="Nuevas",
                   marker_color=LAVENDER)
    fig_nb.add_bar(x=etiquetas, y=-bajas.values, name="Bajas",
                   marker_color=ROJO)
    fig_nb.update_layout(barmode="relative",
                         title="Cuentas nuevas y bajas por mes",
                         yaxis_title="Cuentas")

    fig_coh = go.Figure(go.Heatmap(
        z=retencion.values,
        x=[f"Mes {n}" for n in retencion.columns],
        y=[etiqueta_mes(i) for i in retencion.index],
        colorscale=[[0, FONDO], [1, PURPLE]], zmin=0, zmax=1,
        texttemplate="%{z:.0%}", hoverongaps=False,
    ))
    fig_coh.update_layout(title="Retención por cohorte de alta",
                          xaxis_title="Meses desde alta",
                          yaxis_title="Cohorte")
    fig_coh.update_yaxes(autorange="reversed")

    for f in (fig_activas, fig_nb, fig_coh):
        f.update_layout(**ESTILO_GRAFICA)

    return (f"{ultimo:,}", f"{variacion:+.0%}", f"{bajas_prom:,.0f}",
            f"{tasa:.1%}", fig_activas, fig_nb, fig_coh, None)


# ---------------------------------------------------------------------
# Callback 4: Predicción ML y contrastes de hipótesis
# ---------------------------------------------------------------------
def _calcular_prediccion(sesion, var_contraste):
    def vacio(titulo, kpi="—", mensaje=None):
        fig = px.scatter(title=titulo)
        aviso_div = html.Div(mensaje, style=ESTILO_AVISO) if mensaje else None
        return kpi, kpi, kpi, kpi, fig, "", fig, [], aviso_div

    datos = CACHE.get(sesion) if sesion else None
    aviso = None
    if datos is not None:
        # La base se construye y puntúa una sola vez por archivo (caché)
        base, aviso = obtener_base_corte(sesion, datos)
    elif BASE_CORTE_DEFAULT is not None:
        base = BASE_CORTE_DEFAULT.copy()
        if "prob_churn_30d" not in base.columns:
            base["prob_churn_30d"], aviso = predecir_churn(base)
    else:
        return vacio("Sube un CSV para evaluar riesgo")

    if base.empty:
        return vacio("Sin suficientes cortes temporales", kpi="0")

    necesarias = {"churn_30d", "corte", "monto_prev", "prob_churn_30d",
                  var_contraste}
    faltan = necesarias - set(base.columns)
    if faltan:
        return vacio("Faltan columnas en la base de riesgo",
                     mensaje=f"A la base le faltan columnas: {sorted(faltan)}")

    # 1. Contraste estadístico sobre cortes históricos
    #    (se excluye el último corte, que está censurado)
    hist = (base[base["es_ultimo_corte"] == 0]
            if "es_ultimo_corte" in base.columns else base)
    if hist.empty:
        hist = base

    g_ret = hist[hist["churn_30d"] == 0][var_contraste].dropna()
    g_chu = hist[hist["churn_30d"] == 1][var_contraste].dropna()

    if len(g_ret) > 0 and len(g_chu) > 0:
        _, p_val = mannwhitneyu(g_ret, g_chu, alternative="two-sided")
        texto_hip = (
            f"Mediana Retenidas: {g_ret.median():,.2f} vs. "
            f"Mediana Churn: {g_chu.median():,.2f} | "
            f"Prueba Mann-Whitney U p-valor = {p_val:.4e} "
            f"({'Diferencia estadísticamente significativa' if p_val < 0.05 else 'Sin diferencia significativa'})."
        )
    else:
        texto_hip = "Datos insuficientes para calcular prueba de hipótesis."

    df_plot = hist.copy()
    df_plot["Estado_30d"] = df_plot["churn_30d"].map(
        {0: "Retenida (0)", 1: "Churn 30d (1)"})
    fig_box = px.box(
        df_plot, x="Estado_30d", y=var_contraste, color="Estado_30d",
        color_discrete_map={"Retenida (0)": PURPLE, "Churn 30d (1)": ROJO},
        points=False,
        title=f"Distribución de {var_contraste} por desenlace a 30 días",
    )
    fig_box.update_layout(**ESTILO_GRAFICA, showlegend=False)

    # 2. Scoring en el último corte activo
    ultimo_corte = base[base["corte"] == base["corte"].max()].copy()
    n_eval = len(ultimo_corte)
    alto_riesgo = ultimo_corte[ultimo_corte["prob_churn_30d"] >= 0.60]
    n_alto = len(alto_riesgo)
    monto_riesgo = alto_riesgo["monto_prev"].sum()
    prob_media = ultimo_corte["prob_churn_30d"].mean()

    fig_hist = px.histogram(
        ultimo_corte, x="prob_churn_30d", nbins=25,
        title="Distribución de Probabilidad Predicha de Churn "
              "(Último corte activo)",
        labels={"prob_churn_30d": "Probabilidad de Churn a 30 días"},
        color_discrete_sequence=[PURPLE],
    )
    fig_hist.add_vline(x=0.60, line_dash="dash", line_color=ROJO,
                       annotation_text="Umbral Riesgo Alto (60%)")
    fig_hist.update_layout(**ESTILO_GRAFICA)

    # 3. Tabla Top 50 cuentas en mayor riesgo
    top_riesgo = (ultimo_corte.sort_values("prob_churn_30d", ascending=False)
                  .head(50).copy())
    top_riesgo["prob_pct"] = (
        (top_riesgo["prob_churn_30d"] * 100).round(1).astype(str) + "%")
    top_riesgo["nivel_riesgo"] = np.where(
        top_riesgo["prob_churn_30d"] >= 0.60, "Alto",
        np.where(top_riesgo["prob_churn_30d"] >= 0.35, "Medio", "Bajo"))
    top_riesgo["monto_prev"] = top_riesgo["monto_prev"].round(2)
    columnas_disp = [c["id"] for c in COLUMNAS_TABLA_ML
                     if c["id"] in top_riesgo.columns]

    aviso_div = html.Div(aviso, style=ESTILO_AVISO) if aviso else None

    return (
        f"{n_eval:,}",
        f"{n_alto:,}",
        f"${monto_riesgo:,.0f}",
        f"{prob_media:.1%}",
        fig_box,
        texto_hip,
        fig_hist,
        top_riesgo[columnas_disp].to_dict("records"),
        aviso_div,
    )


@app.callback(
    Output("ml-kpi-evaluadas", "children"),
    Output("ml-kpi-alto-riesgo", "children"),
    Output("ml-kpi-monto-riesgo", "children"),
    Output("ml-kpi-prob-media", "children"),
    Output("grafica-contraste-ml", "figure"),
    Output("ml-texto-hipotesis", "children"),
    Output("grafica-dist-riesgo", "figure"),
    Output("tabla-riesgo-ml", "data"),
    Output("ml-aviso", "children"),
    Input("almacen-sesion", "data"),
    Input("ml-var-contraste", "value"),
)
def actualizar_prediccion(sesion, var_contraste):
    """Envoltura: si algo falla, lo muestra en pantalla en vez de dejarla vacía."""
    try:
        return _calcular_prediccion(sesion, var_contraste)
    except Exception as e:
        traceback.print_exc()
        fig = px.scatter(title="No se pudo calcular la predicción")
        aviso = html.Div(f"Error: {type(e).__name__}: {e}",
                         style=ESTILO_AVISO)
        return "—", "—", "—", "—", fig, "", fig, [], aviso


# ---------------------------------------------------------------------
# Callback 5: Simulador interactivo "What-If"
# ---------------------------------------------------------------------
@app.callback(
    Output("sim-resultado", "children"),
    Input("sim-dias", "value"),
    Input("sim-pagos", "value"),
    Input("sim-prop-paid", "value"),
    Input("sim-monto", "value"),
    Input("sim-moneda", "value"),
    Input("sim-descuento", "value"),
)
def simular_riesgo(dias, pagos, prop_paid, monto, moneda, descuento):
    # Los controles pueden mandar None si el usuario borra el valor
    dias = 0 if dias is None else dias
    pagos = 1 if pagos is None else pagos
    prop_paid = 1.0 if prop_paid is None else prop_paid

    fila = pd.DataFrame([{
        "pagos_prev": pagos,
        "monto_prev": float(monto or 0),
        "prop_paid_prev": prop_paid,
        "prop_prorrateo_prev": 0.0,
        "tuvo_descuento_prev": descuento or 0,
        "dias_desde_ultimo_pago": dias,
        "racha_meses_pagados": min(pagos, 12),
        "moneda_principal": moneda or "MXN",
        "concepto_principal": "plan_base",
    }])
    probs, aviso = predecir_churn(fila)
    prob = float(probs[0])

    if prob >= 0.60:
        color, etiqueta = ROJO, "RIESGO ALTO DE ABANDONO"
    elif prob >= 0.35:
        color, etiqueta = AMBAR, "RIESGO MODERADO"
    else:
        color, etiqueta = VERDE, "CUENTA SALUDABLE (BAJO RIESGO)"

    resultado = [
        html.P("Probabilidad estimada de churn en los próximos 30 días:",
               style={"margin": "0", "fontSize": "13px", "color": "#475569"}),
        html.H2(f"{prob:.1%}", style={"margin": "6px 0", "color": color,
                                      "fontSize": "34px"}),
        html.Span(etiqueta, style={
            "backgroundColor": color, "color": BLANCO, "padding": "4px 12px",
            "borderRadius": "12px", "fontSize": "12px", "fontWeight": "700"
        }),
    ]
    if aviso:
        resultado.append(html.P(aviso, style={
            "fontSize": "11px", "color": "#A35E00", "margin": "10px 0 0 0"}))
    return resultado


# ---------------------------------------------------------------------
# Callback 6: Descargar plantilla
# ---------------------------------------------------------------------
@app.callback(
    Output("descarga-plantilla", "data"),
    Input("boton-plantilla", "n_clicks"),
    prevent_initial_call=True,
)
def descargar_plantilla(n_clicks):
    return dcc.send_string(PLANTILLA_CSV, "plantilla_cobros_partidas.csv")


if __name__ == "__main__":
    app.run(debug=True, port=8052)