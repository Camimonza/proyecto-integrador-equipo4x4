from dash import (Dash, Input, Output, State, dash_table, dcc, html,
                  no_update)
from dash.dash_table import FormatTemplate
from dash.exceptions import PreventUpdate
from collections import OrderedDict
import base64
import io
import os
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
CORAL_SUAVE = "#FDECEA"
GRIS = "#94A3B8"
TEXTO_SECUNDARIO = "#68778D"
VERDE = "#10B981"
AMBAR = "#F59E0B"

# ---------------------------------------------------------------------
# Búsqueda y carga automática de artefactos y datos (data/ o datos/)
# ---------------------------------------------------------------------
RUTA_BASE = os.path.dirname(os.path.abspath(__file__))


def buscar_archivo(rutas_relativas):
    for rel in rutas_relativas:
        ruta = os.path.join(RUTA_BASE, *rel)
        if os.path.exists(ruta):
            return ruta
    return None


RUTA_MODELO = buscar_archivo([
    ("..", "models", "modelo_churn_30d.joblib"),
    ("models", "modelo_churn_30d.joblib"),
])

RUTA_COBROS_DEFAULT = buscar_archivo([
    ("..", "data", "cobros_partidas.csv"),
    ("data", "cobros_partidas.csv"),
    ("..", "datos", "cobros_partidas.csv"),
    ("datos", "cobros_partidas.csv"),
])

RUTA_HO5_DEFAULT = buscar_archivo([
    ("..", "data", "HO5_Churn_Engine_Output_2026-10-31.csv"),
    ("data", "HO5_Churn_Engine_Output_2026-10-31.csv"),
    ("..", "datos", "HO5_Churn_Engine_Output_2026-10-31.csv"),
    ("datos", "HO5_Churn_Engine_Output_2026-10-31.csv"),
    ("..", "data", "scores_bi_2026-10-31.csv"),
    ("data", "scores_bi_2026-10-31.csv"),
    ("..", "datos", "scores_bi_2026-10-31.csv"),
    ("datos", "scores_bi_2026-10-31.csv"),
])

RUTA_CORTE_DEFAULT = buscar_archivo([
    ("..", "data", "base_cuenta_corte.csv"),
    ("data", "base_cuenta_corte.csv"),
    ("..", "datos", "base_cuenta_corte.csv"),
    ("datos", "base_cuenta_corte.csv"),
])

ARTEFACTO_MODELO = joblib.load(RUTA_MODELO) if RUTA_MODELO else None
HO5_DEFAULT = pd.read_csv(RUTA_HO5_DEFAULT) if RUTA_HO5_DEFAULT else None
BASE_CORTE_DEFAULT = pd.read_csv(RUTA_CORTE_DEFAULT) if RUTA_CORTE_DEFAULT else None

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

ESTILO_DOC_MD = {
    "backgroundColor": FONDO,
    "borderLeft": f"4px solid {PURPLE}",
    "borderRadius": "6px",
    "padding": "10px 14px",
    "marginTop": "12px",
    "fontSize": "13px",
    "color": NAVY,
    "lineHeight": "1.5",
}

ESTILO_GRAFICA = dict(
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(255,255,255,1)",
    font=dict(color=NAVY),
    title_font=dict(color=NAVY, size=16),
    margin=dict(t=50, b=30, l=20, r=20),
)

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

CACHE = OrderedDict()
MAX_SESIONES = 8


def guardar_datos(df, sesion_anterior=None):
    if sesion_anterior and sesion_anterior != "default":
        CACHE.pop(sesion_anterior, None)
    sesion = uuid.uuid4().hex
    CACHE[sesion] = df
    while len(CACHE) > MAX_SESIONES:
        clave_vieja = next(iter(CACHE))
        if clave_vieja == "default" and len(CACHE) > 1:
            CACHE.move_to_end("default")
            clave_vieja = next(iter(CACHE))
        CACHE.pop(clave_vieja, None)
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


# Cargar cobros_partidas.csv por defecto si existe
DF_COBROS_DEFAULT = None
if RUTA_COBROS_DEFAULT:
    try:
        df_tmp = pd.read_csv(RUTA_COBROS_DEFAULT)
        DF_COBROS_DEFAULT, _ = preparar_datos(df_tmp)
        CACHE["default"] = DF_COBROS_DEFAULT
    except Exception:
        DF_COBROS_DEFAULT = None


def extraer_importancia_modelo():
    """Extrae los coeficientes de la regresión logística desde ARTEFACTO_MODELO."""
    if ARTEFACTO_MODELO is None:
        return pd.DataFrame()
    try:
        pipe = ARTEFACTO_MODELO["pipeline"]
        clf = pipe.steps[-1][1]
        if not hasattr(clf, "coef_"):
            return pd.DataFrame()

        coefs = clf.coef_[0]
        nombres = None
        if len(pipe.steps) > 1 and hasattr(pipe.steps[0][1], "get_feature_names_out"):
            try:
                nombres = list(pipe.steps[0][1].get_feature_names_out())
            except Exception:
                nombres = None

        if nombres is None or len(nombres) != len(coefs):
            cols = ARTEFACTO_MODELO.get("cols_num", []) + ARTEFACTO_MODELO.get("cols_cat", [])
            if len(cols) == len(coefs):
                nombres = cols
            else:
                nombres = [f"Variable {i+1}" for i in range(len(coefs))]

        nombres_limpios = [
            n.replace("num__", "").replace("cat__", "").replace("_", " ")
            for n in nombres
        ]
        df_imp = pd.DataFrame({
            "Variable": nombres_limpios,
            "Coeficiente": coefs,
            "Abs": np.abs(coefs),
            "Direccion": np.where(coefs >= 0, "Aumenta riesgo", "Reduce riesgo"),
        }).sort_values("Abs", ascending=False).head(10).sort_values("Coeficiente")
        return df_imp
    except Exception:
        return pd.DataFrame()


DF_IMPORTANCIA = extraer_importancia_modelo()


# ---------------------------------------------------------------------
# Ingeniería de características (para contraste histórico o CSV nuevo)
# ---------------------------------------------------------------------

import traceback


def predecir_prob(df_in, fallback=None):
    """Predice prob. de churn con mod30 alineando columnas al pipeline.
    Si algo falla, imprime el traceback en la terminal y usa un fallback."""
    try:
        pipe = ARTEFACTO_MODELO["pipeline"]
        cols_num = list(ARTEFACTO_MODELO.get("cols_num", []))
        cols_cat = list(ARTEFACTO_MODELO.get("cols_cat", []))
        X = df_in.copy()
        for c in cols_num:
            if c not in X.columns:
                X[c] = 0
            X[c] = pd.to_numeric(X[c], errors="coerce").fillna(0)
        for c in cols_cat:
            if c not in X.columns:
                X[c] = "desconocido"
            X[c] = X[c].astype(str)
        cols = cols_num + cols_cat
        if hasattr(pipe, "feature_names_in_"):
            cols = list(pipe.feature_names_in_)
            for c in cols:
                if c not in X.columns:
                    X[c] = 0
        return pipe.predict_proba(X[cols])[:, 1]
    except Exception:
        print("\n[ERROR predecir_prob] Revisa columnas del modelo vs. datos:")
        traceback.print_exc()
        if fallback is not None:
            return fallback
        raise


def construir_base_corte_desde_partidas(df):
    """Construye la base cuenta-corte desde el CSV de partidas y aplica mod30."""
    facturas = (
        df.groupby(["account_id", "factura_id", "fecha_factura", "estado_factura", "moneda"], as_index=False)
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
    cortes = pd.date_range(fecha_min + pd.Timedelta(days=30), fecha_max, freq="30D")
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
            concepto_principal=("concepto_top", lambda s: s.value_counts().index[0]),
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

    base = pd.concat(registros, ignore_index=True)

    score = 1 / (1 + np.exp(-(0.06 * (base["dias_desde_ultimo_pago"] - 25) - 0.15 * base["pagos_prev"])))
    if ARTEFACTO_MODELO is not None:
        base["prob_churn_30d"] = predecir_prob(base, fallback=score.values)
    else:
        base["prob_churn_30d"] = score

    return base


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
        html.P(titulo, style={"fontWeight": "600", "color": NAVY, "margin": "0"}),
        html.H2(id=id_valor, style={"color": PURPLE, "fontWeight": "700", "margin": "8px 0 0 0"}),
    ]
    if subtitulo:
        elementos.append(html.P(subtitulo, style={"fontSize": "12px", "color": "#68778D", "margin": "4px 0 0 0"}))
    return html.Div(elementos, style=ESTILO_TARJETA)


def tarjeta_grafica(id_grafica, descripcion_md, estilo_extra=None):
    """Tarjeta con gráfica + bloque Markdown de documentación."""
    estilo = {**ESTILO_TARJETA, **(estilo_extra or {})}
    return html.Div([
        dcc.Graph(id=id_grafica),
        dcc.Markdown(descripcion_md, style=ESTILO_DOC_MD),
    ], style=estilo)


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

# Tabla de cuentas en riesgo (compatible con HO5_Churn_Engine_Output y cálculo en vivo)
COLUMNAS_TABLA_ML = [
    {"name": "Cuenta", "id": "account_id"},
    {"name": "Moneda", "id": "moneda_principal"},
    {"name": "Plan / Concepto", "id": "plan_concepto"},
    {"name": "Pagos Prev.", "id": "pagos_prev", "type": "numeric"},
    {"name": "Días sin pago", "id": "dias_sin_pago", "type": "numeric"},
    {"name": "Valor Mensual / Hist.", "id": "valor_riesgo", "type": "numeric",
     "format": FormatTemplate.money(2)},
    {"name": "Prob. Churn 30d", "id": "prob_pct"},
    {"name": "Nivel de Riesgo", "id": "nivel_riesgo"},
    {"name": "Acción Sugerida", "id": "accion_sugerida"},
    {"name": "Canal", "id": "canal_contacto"},
]


ESTILO_TABLA_BASE = [
    {"if": {"row_index": "odd"}, "backgroundColor": FONDO},
]

ESTILO_TABLA_RIESGO = ESTILO_TABLA_BASE + [
    {"if": {"filter_query": '{nivel_riesgo} = "Alto"'},
     "backgroundColor": "#FEE2E2", "color": "#991B1B", "fontWeight": "600"},
    {"if": {"filter_query": '{nivel_riesgo} = "Medio"'},
     "backgroundColor": "#FEF3C7", "color": "#92400E"},
]


def estilo_condicional_tabla(fecha_corte=None):
    """Resalta en coral las 'Última Factura' con > 30 días de antigüedad
    respecto al último día del periodo filtrado."""
    reglas = list(ESTILO_TABLA_BASE)
    if fecha_corte:
        reglas.append({
            "if": {"filter_query": f'{{Ultima_Factura}} < "{fecha_corte}"',
                   "column_id": "Ultima_Factura"},
            "backgroundColor": CORAL_SUAVE,
            "color": ROJO,
            "fontWeight": "700",
        })
    return reglas


def tabla(id_tabla, columnas=COLUMNAS_TABLA, reglas=None):
    return dash_table.DataTable(
        id=id_tabla,
        columns=columnas,
        data=[],
        page_size=10,
        sort_action="native",
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": NAVY, "color": BLANCO,
                      "fontWeight": "600", "border": "none"},
        style_cell={"fontFamily": "Arial", "padding": "8px", "fontSize": "13px",
                    "textAlign": "left", "border": f"1px solid {BORDE}"},
        style_data_conditional=reglas if reglas is not None else ESTILO_TABLA_BASE,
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
    resumen["Ultima_Factura"] = resumen["Ultima_Factura"].dt.strftime("%Y-%m-%d")
    return resumen.to_dict("records")


def etiqueta_mes(i):
    return f"{i // 12}-{i % 12 + 1:02d}"


def calcular_churn(datos):
    facturas = datos.drop_duplicates("factura_id")[["account_id", "fecha_factura"]].copy()
    facturas["mes_i"] = (facturas["fecha_factura"].dt.year * 12 + facturas["fecha_factura"].dt.month - 1)
    por_cuenta = facturas.groupby("account_id")["mes_i"].agg(primero="min", ultimo="max")
    mes_ini, mes_fin = facturas["mes_i"].min(), facturas["mes_i"].max()
    if mes_fin == mes_ini:
        return None
    meses = range(mes_ini, mes_fin + 1)

    activas = facturas.groupby("mes_i")["account_id"].nunique().reindex(meses, fill_value=0)
    nuevas = por_cuenta[por_cuenta["primero"] > mes_ini].groupby("primero").size().reindex(meses, fill_value=0)
    bajas = (por_cuenta[por_cuenta["ultimo"] < mes_fin]
             .assign(mes_baja=lambda t: t["ultimo"] + 1)
             .groupby("mes_baja").size().reindex(meses, fill_value=0))

    cohorte = facturas.merge(por_cuenta["primero"], left_on="account_id", right_index=True)
    cohorte["n"] = cohorte["mes_i"] - cohorte["primero"]
    tabla_coh = cohorte.pivot_table(index="primero", columns="n", values="account_id", aggfunc="nunique")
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

        tarjeta_grafica(
            "grafica-dia",
            "**Ingresos por día:** Muestra la evolución diaria del monto facturado "
            "por partidas según los filtros activos. La línea horizontal punteada en "
            "rojo marca el **promedio diario** del periodo para identificar rápidamente "
            "días por encima o por debajo del desempeño esperado.",
            estilo_extra={"marginBottom": "25px"},
        ),

        html.Div([
            tarjeta_grafica(
                "grafica-concepto",
                "**Ingresos por concepto (Top 5 + Otros):** Presenta en barras horizontales "
                "los **5 conceptos de mayor facturación** en púrpura y agrupa el resto en "
                "**Otros** (gris) para reducir el ruido visual. Las etiquetas muestran el "
                "monto exacto y su participación porcentual.",
            ),
            tarjeta_grafica(
                "grafica-estado",
                "**Ingresos por estado de factura:** Desglosa el monto facturado por "
                "estatus (`paid`, `open`, `uncollectible`, `void`). Permite dimensionar "
                "la proporción de ingresos cobrados frente a cuentas abiertas o incobrables.",
            ),
        ], style=ESTILO_FILA),

        html.H3("Top Cuentas por Monto Facturado", style={"color": NAVY}),
        dcc.Markdown(
            "**Formato condicional:** Las fechas de *Última Factura* con más de "
            "**30 días de antigüedad** respecto al cierre del periodo se resaltan en "
            "**rojo** como alerta de posible inactividad o riesgo de baja.",
            style={**ESTILO_DOC_MD, "marginTop": "0", "marginBottom": "14px"},
        ),
        dcc.Tabs(
            colors={"border": BORDE, "primary": PURPLE, "background": FONDO},
            children=[
                dcc.Tab(label="Todas las cuentas", children=tabla("tabla-todas")),
                dcc.Tab(label="Pagadas (paid)", children=tabla("tabla-pagadas")),
                dcc.Tab(label="En riesgo (open / uncollectible)", children=tabla("tabla-riesgo")),
            ],
        ),
    ]


def vista_churn():
    return [
        html.H3("Churn Engine — Ventana de 30 días",
                style={"color": NAVY, "marginTop": "0", "marginBottom": "8px"}),
        html.P(
            "Esta vista usa todo el archivo y no cambia con los filtros. Opera bajo una "
            "ventana de 30 días (ciclo mensual): una cuenta se considera dada de baja "
            "cuando no vuelve a presentar facturas en los meses posteriores. Es una "
            "aproximación: las bajas del último mes pueden estar sobrestimadas si aún "
            "faltan facturas por emitir.",
            style={"color": TEXTO_SECUNDARIO, "marginTop": "0"}),
        html.Div(id="churn-aviso"),
        html.Div([
            tarjeta("Cuentas activas (último mes)", "churn-kpi-activas"),
            tarjeta("Cambio vs. el mes con más cuentas", "churn-kpi-variacion"),
            tarjeta("Bajas por mes (promedio)", "churn-kpi-bajas"),
            tarjeta("Churn mensual a 30 días (aprox.)", "churn-kpi-tasa"),
        ], style=ESTILO_FILA),

        html.Div([
            tarjeta_grafica(
                "grafica-activas",
                "**Cuentas activas por mes:** Conteo mensual de cuentas únicas con al "
                "menos una factura emitida. Permite monitorear el crecimiento o "
                "contracción neta de la base activa en ventanas de 30 días.",
            ),
            tarjeta_grafica(
                "grafica-nuevas-bajas",
                "**Cuentas nuevas y bajas por mes:** Compara las altas (primer mes de "
                "facturación, en lavanda) contra las bajas inferidas a 30 días (primer "
                "mes sin factura, en rojo) para evaluar el balance neto de clientes.",
            ),
        ], style=ESTILO_FILA),

        tarjeta_grafica(
            "grafica-cohorte",
            "**Retención por cohorte (ciclos de 30 días):** Agrupa las cuentas según el "
            "mes de su primera factura y muestra el porcentaje que continúa facturando "
            "en los meses siguientes (`Mes 0`, `Mes 1`, `Mes 2`...). Tonos más intensos "
            "indican mayor retención.",
            estilo_extra={"marginBottom": "25px"},
        ),
    ]


def vista_prediccion():
    """Pestaña 3: Modelo Predictivo de Churn (30 días), Priorización Top-K y Explicabilidad."""
    estado_modelo = (
        "Modelo cargado: Regresión Logística Balanceada (mod30)"
        if ARTEFACTO_MODELO is not None
        else "Aviso: models/modelo_churn_30d.joblib no encontrado (usando aproximación)."
    )
    fuente_scores = (
        f" | Motor de scoring: {os.path.basename(RUTA_HO5_DEFAULT)}"
        if HO5_DEFAULT is not None
        else " | Scoring calculado en vivo sobre el corte activo"
    )

    return [
        html.Div([
            html.Span(estado_modelo + fuente_scores, style={
                "backgroundColor": "#EDE9FE", "color": PURPLE,
                "padding": "6px 12px", "borderRadius": "6px",
                "fontSize": "13px", "fontWeight": "600"
            })
        ], style={"marginBottom": "18px"}),

        # Controles Operativos (Capacidad Top-K y Umbral)
        html.Div([
            html.Div([
                html.Label("Capacidad operativa semanal (Top-K cuentas a priorizar):",
                           style={"fontWeight": "600", "fontSize": "13px", "color": NAVY}),
                dcc.Slider(
                    id="ml-slider-topk", min=10, max=100, step=10, value=30,
                    marks={10: "Top 10", 20: "Top 20", 30: "Top 30", 50: "Top 50", 75: "Top 75", 100: "Top 100"},
                ),
            ], style={"flex": "1", "minWidth": "260px"}),

            html.Div([
                html.Label("Umbral de alerta para Riesgo Alto (%):",
                           style={"fontWeight": "600", "fontSize": "13px", "color": NAVY}),
                dcc.Slider(
                    id="ml-slider-umbral", min=30, max=90, step=5, value=60,
                    marks={30: "30%", 45: "45%", 60: "60%", 75: "75%", 90: "90%"},
                ),
            ], style={"flex": "1", "minWidth": "260px"}),
        ], style={**ESTILO_TARJETA, "display": "flex", "gap": "30px", "flexWrap": "wrap", "marginBottom": "22px"}),

        # KPIs del Modelo Predictivo
        html.Div([
            tarjeta("Cuentas activas evaluadas", "ml-kpi-evaluadas", "En el último corte de 30 días"),
            tarjeta("Cuentas en Riesgo Alto", "ml-kpi-alto-riesgo", "Según el umbral seleccionado"),
            tarjeta("Valor en riesgo (Top-K)", "ml-kpi-monto-riesgo", "Suma de valor en la lista prioritaria"),
            tarjeta("Probabilidad promedio", "ml-kpi-prob-media", "Score medio de la cartera activa"),
        ], style=ESTILO_FILA),

        # Sección 1: Simulador What-If + Explicabilidad del Modelo
        html.Div([
            # Columna Izquierda: Simulador
            html.Div([
                html.H3("Simulador de Riesgo de Churn (30 días)", style={"color": NAVY, "marginTop": "0"}),
                html.P("Ajusta las variables operativas de una cuenta para simular su probabilidad de abandono:",
                       style={"fontSize": "13px", "color": "#68778D"}),

                html.Label("Días desde el último pago:", style={"fontWeight": "600", "fontSize": "13px"}),
                dcc.Slider(id="sim-dias", min=0, max=90, step=1, value=15,
                           marks={0: "0d", 15: "15d", 30: "30d", 60: "60d", 90: "90d"}),

                html.Label("Pagos previos realizados:", style={"fontWeight": "600", "fontSize": "13px", "marginTop": "10px", "display": "block"}),
                dcc.Slider(id="sim-pagos", min=1, max=24, step=1, value=4,
                           marks={1: "1", 6: "6", 12: "12", 18: "18", 24: "24"}),

                html.Label("Proporción de facturas pagadas (0 a 1):", style={"fontWeight": "600", "fontSize": "13px", "marginTop": "10px", "display": "block"}),
                dcc.Slider(id="sim-prop-paid", min=0.0, max=1.0, step=0.05, value=1.0,
                           marks={0: "0%", 0.5: "50%", 1: "100%"}),

                html.Div([
                    html.Div([
                        html.Label("Monto acumulado ($):", style={"fontWeight": "600", "fontSize": "13px"}),
                        dcc.Input(id="sim-monto", type="number", value=4500, min=0, step=100,
                                  style={"width": "100%", "padding": "6px", "borderRadius": "6px", "border": f"1px solid {BORDE}"}),
                    ], style={"flex": "1"}),

                    html.Div([
                        html.Label("Moneda:", style={"fontWeight": "600", "fontSize": "13px"}),
                        dcc.Dropdown(id="sim-moneda", options=["MXN", "USD"], value="MXN", clearable=False),
                    ], style={"flex": "1"}),

                    html.Div([
                        html.Label("Tuvo descuento:", style={"fontWeight": "600", "fontSize": "13px"}),
                        dcc.Dropdown(id="sim-descuento",
                                     options=[{"label": "No", "value": 0}, {"label": "Sí", "value": 1}],
                                     value=0, clearable=False),
                    ], style={"flex": "1"}),
                ], style={"display": "flex", "gap": "12px", "marginTop": "14px"}),

                html.Div(id="sim-resultado", style={
                    "marginTop": "20px", "padding": "16px", "borderRadius": "10px",
                    "backgroundColor": FONDO, "border": f"1px solid {BORDE}", "textAlign": "center"
                }),
            ], style={**ESTILO_TARJETA, "flex": "1.05"}),

            # Columna Derecha: Explicabilidad (Coeficientes del modelo)
            html.Div([
                html.H3("Explicabilidad del Modelo (Peso de Variables)", style={"color": NAVY, "marginTop": "0"}),
                html.P("Coeficientes estandarizados de la Regresión Logística (mod30). "
                       "Valores positivos empujan el riesgo de churn; negativos actúan como factor protector.",
                       style={"fontSize": "13px", "color": "#68778D", "marginBottom": "8px"}),
                dcc.Graph(id="grafica-importancia-ml"),
            ], style={**ESTILO_TARJETA, "flex": "1.15"}),
        ], style=ESTILO_FILA),

        # Sección 2: Distribución de Riesgo + Contraste Mann-Whitney U
        html.Div([
            html.Div([
                dcc.Graph(id="grafica-dist-riesgo"),
            ], style={**ESTILO_TARJETA, "flex": "1"}),

            html.Div([
                html.H3("Validación Estadística (Mann-Whitney U)", style={"color": NAVY, "marginTop": "0"}),
                html.Div([
                    html.Label("Variable a contrastar (Churn vs. Retenida):", style={"fontWeight": "600", "fontSize": "13px"}),
                    dcc.Dropdown(
                        id="ml-var-contraste",
                        options=[
                            {"label": "Días desde el último pago", "value": "dias_desde_ultimo_pago"},
                            {"label": "Número de pagos previos", "value": "pagos_prev"},
                            {"label": "Proporción de facturas pagadas", "value": "prop_paid_prev"},
                            {"label": "Monto histórico pagado", "value": "monto_prev"},
                        ],
                        value="dias_desde_ultimo_pago",
                        clearable=False,
                    ),
                ], style={"marginBottom": "8px"}),
                html.Div(id="ml-texto-hipotesis", style={"fontSize": "12px", "color": "#475569", "marginBottom": "6px"}),
                dcc.Graph(id="grafica-contraste-ml"),
            ], style={**ESTILO_TARJETA, "flex": "1"}),
        ], style=ESTILO_FILA),

        # Sección 3: Tabla Prioritaria Top-K
        html.H3(id="titulo-tabla-ml", children="Lista Prioritaria de Cuentas en Riesgo (30 días)", style={"color": NAVY}),
        tabla("tabla-riesgo-ml", COLUMNAS_TABLA_ML, reglas=ESTILO_TABLA_RIESGO),

        # Sección 4: Metodología, Alcance y Limitaciones (requisito de rúbrica)
        html.Div([
            html.H4("Metodología, Supuestos y Limitaciones del Modelo", style={"color": NAVY, "marginTop": "0", "marginBottom": "10px"}),
            html.Ul([
                html.Li([html.Strong("Horizonte y granularidad: "),
                         "Predicción de churn a 30 días evaluada a nivel cuenta-corte (una observación por cuenta activa en cada corte mensual)."]),
                html.Li([html.Strong("Enfoque operativo (Priorización Top-K): "),
                         "El modelo usa Regresión Logística con balanceo de clases (class_weight='balanced') para maximizar la detección de cuentas en riesgo. "
                         "Por ello, las probabilidades crudas tienden a ser altas y se utilizan principalmente como ranking de priorización ajustado a la capacidad semanal del equipo (slider Top-K)."]),
                html.Li([html.Strong("Alcance de datos: "),
                         "Las señales provienen exclusivamente del histórico de facturación y cobranza. No incluye telemetría de uso del producto, tickets de soporte ni encuestas NPS."]),
                html.Li([html.Strong("Censura al final del periodo: "),
                         "El último corte activo se utiliza únicamente para inferencia operativa y se excluye del contraste estadístico histórico (Mann-Whitney U) para evitar sesgo por ventana incompleta."]),
            ], style={"margin": "0", "paddingLeft": "20px", "fontSize": "13px", "color": "#475569", "lineHeight": "1.6"}),
        ], style={**ESTILO_TARJETA, "marginTop": "25px", "backgroundColor": "#FAF9FE"}),
    ]


# Valores iniciales para los filtros si cobros_partidas.csv cargó automáticamente
if DF_COBROS_DEFAULT is not None:
    _ESTADOS_INIT = sorted(DF_COBROS_DEFAULT["estado_factura"].unique())
    _MONEDAS_INIT = sorted(DF_COBROS_DEFAULT["moneda"].unique())
    _MONEDAS_VAL_INIT = ["MXN"] if "MXN" in _MONEDAS_INIT else _MONEDAS_INIT[:1]
    _CONCEPTOS_INIT = sorted(DF_COBROS_DEFAULT["concepto"].unique())
    _CUENTAS_INIT = sorted(DF_COBROS_DEFAULT["account_id"].unique())
    _FECHA_MIN_INIT = DF_COBROS_DEFAULT["fecha_factura"].min().date()
    _FECHA_MAX_INIT = DF_COBROS_DEFAULT["fecha_factura"].max().date()
    _SESION_INIT = "default"
    _ESTILO_BIENVENIDA_INIT = {**ESTILO_TARJETA, "display": "none"}
    _ESTILO_DASH_INIT = {"display": "block"}
    _MSG_CARGA_INIT = f"Cargado automáticamente: {len(DF_COBROS_DEFAULT):,} partidas."
    _SUBTITULO_INIT = f"Datos del {_FECHA_MIN_INIT:%d-%b-%Y} al {_FECHA_MAX_INIT:%d-%b-%Y} (carga automática desde {os.path.basename(RUTA_COBROS_DEFAULT)})"
else:
    _ESTADOS_INIT, _MONEDAS_INIT, _MONEDAS_VAL_INIT = [], [], []
    _CONCEPTOS_INIT, _CUENTAS_INIT = [], []
    _FECHA_MIN_INIT, _FECHA_MAX_INIT = None, None
    _SESION_INIT = None
    _ESTILO_BIENVENIDA_INIT = {**ESTILO_TARJETA, "display": "block"}
    _ESTILO_DASH_INIT = {"display": "none"}
    _MSG_CARGA_INIT = "No se detectó cobros_partidas.csv en data/ o datos/. Sube un archivo."
    _SUBTITULO_INIT = ""


# Layout principal
app.layout = html.Div([
    dcc.Store(id="almacen-sesion", storage_type="memory", data=_SESION_INIT),
    dcc.Download(id="descarga-plantilla"),

    # Barra lateral
    html.Div([
        html.H2("Datos", style={"color": BLANCO, "marginTop": "0"}),
        dcc.Upload(
            id="subir-csv",
            children=html.Div([
                "Opcional: sube otro CSV o ",
                html.A("selecciónalo", style={"color": LAVENDER, "fontWeight": "600", "textDecoration": "underline"}),
            ]),
            style=ESTILO_UPLOAD,
            multiple=False,
            max_size=50 * 1024 * 1024,
        ),
        html.Div(id="mensaje-carga", children=_MSG_CARGA_INIT,
                 style={"color": BLANCO, "fontSize": "12px", "marginTop": "10px"}),
        html.Button("Descargar plantilla CSV", id="boton-plantilla", n_clicks=0, style=ESTILO_BOTON),

        html.H2("Filtros (Cobranza)", style={"color": BLANCO, "marginTop": "30px"}),
        filtro("Estado de Factura", dcc.Dropdown(id="filtro-estado", options=_ESTADOS_INIT, value=_ESTADOS_INIT, multi=True)),
        filtro("Moneda", dcc.Dropdown(id="filtro-moneda", options=_MONEDAS_INIT, value=_MONEDAS_VAL_INIT, multi=True)),
        filtro("Concepto", dcc.Dropdown(id="filtro-concepto", options=_CONCEPTOS_INIT, value=_CONCEPTOS_INIT, multi=True)),
        filtro("Cuenta (vacío = todas)", dcc.Dropdown(id="filtro-cuenta", options=_CUENTAS_INIT, value=[], multi=True, placeholder="Buscar cuenta...")),
        filtro("Prorrateo", dcc.Dropdown(id="filtro-prorrateo", options=OPCIONES_PRORRATEO, value="todas", clearable=False)),
        filtro("Descuento", dcc.Dropdown(id="filtro-descuento", options=OPCIONES_DESCUENTO, value="todas", clearable=False)),
        filtro("Partidas en $0", dcc.Dropdown(id="filtro-ceros", options=OPCIONES_CEROS, value="mostrar", clearable=False)),
        filtro("Periodo", dcc.DatePickerRange(
            id="filtro-periodo",
            display_format="DD/MM/YYYY",
            min_date_allowed=_FECHA_MIN_INIT,
            max_date_allowed=_FECHA_MAX_INIT,
            start_date=_FECHA_MIN_INIT,
            end_date=_FECHA_MAX_INIT,
        )),
    ], style=ESTILO_SIDEBAR),

    # Contenido principal
    html.Div([
        html.H1("Dashboard de Control Cobros, Churn y Predicción", style={"color": NAVY, "marginTop": "0"}),

        html.Div(id="bienvenida", children=[
            html.H3("Sube tu archivo para ver el dashboard", style={"color": NAVY, "marginTop": "0"}),
            html.P("Usa el cuadro «Datos» de la barra lateral para subir cobros_partidas.csv. "
                   "Al cargarlo se activarán las vistas de Cobranza, Churn histórico y el Modelo Predictivo a 30 días."),
            html.P("Columnas necesarias:", style={"fontWeight": "600", "marginBottom": "4px"}),
            html.Code(", ".join(COLUMNAS_REQUERIDAS)),
        ], style=_ESTILO_BIENVENIDA_INIT),

        html.Div(id="contenido-dashboard", style=_ESTILO_DASH_INIT, children=[
            html.P(id="subtitulo-datos", children=_SUBTITULO_INIT, style={"color": "#68778D"}),
            dcc.Tabs(
                id="vista",
                value="cobranza",
                colors={"border": BORDE, "primary": PURPLE, "background": FONDO},
                style={"marginBottom": "24px"},
                children=[
                    dcc.Tab(label="1. Cobranza", value="cobranza",
                            children=html.Div(vista_cobranza(), style={"paddingTop": "24px"})),
                    dcc.Tab(label="2. Churn Histórico", value="churn",
                            children=html.Div(vista_churn(), style={"paddingTop": "24px"})),
                    dcc.Tab(label="3. Riesgo & Predicción (ML)", value="prediccion",
                            children=html.Div(vista_prediccion(), style={"paddingTop": "24px"})),
                ],
            ),
        ]),
    ], style=ESTILO_CONTENIDO),
], style=ESTILO_PAGINA)


# ---------------------------------------------------------------------
# Callback 1: Cargar CSV opcional y actualizar filtros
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
        return (no_update, html.Span(texto, style={"color": "#FFB4B4"}), *([no_update] * 15))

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
        f"Datos del {fecha_min:%d-%b-%Y} al {fecha_max:%d-%b-%Y} (archivo subido: {nombre})",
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
    Output("tabla-todas", "style_data_conditional"),
    Output("tabla-pagadas", "style_data_conditional"),
    Output("tabla-riesgo", "style_data_conditional"),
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
        return ("—", "—", "—", "—", fig, fig, fig, [], [], [],
                ESTILO_TABLA_BASE, ESTILO_TABLA_BASE, ESTILO_TABLA_BASE, aviso)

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
                              style={"backgroundColor": "#FFF4E0", "color": "#A35E00",
                                     "padding": "12px 16px", "borderRadius": "6px", "marginBottom": "16px"}))

    ingresos = filtrados["monto_partida"].sum()
    cantidad = int(filtrados["cantidad"].sum())
    promedio = ingresos / len(filtrados)
    dias = filtrados["fecha_factura"].nunique()

    # 1. Ingresos por día + línea roja del promedio diario
    por_dia = filtrados.groupby("fecha_factura", as_index=False)["monto_partida"].sum()
    promedio_diario = por_dia["monto_partida"].mean()
    fig_dia = px.line(por_dia, x="fecha_factura", y="monto_partida", title="Ingresos por día",
                      labels={"fecha_factura": "Fecha", "monto_partida": "Monto"},
                      color_discrete_sequence=[PURPLE])
    fig_dia.update_traces(line=dict(width=3))
    fig_dia.add_hline(
        y=promedio_diario, line_dash="dash", line_color=ROJO, line_width=2,
        annotation_text=f"Promedio diario: ${promedio_diario:,.0f}",
        annotation_position="top left", annotation_font_color=ROJO,
    )

    # 2. Ingresos por concepto: Top 5 + Otros (barras horizontales con etiquetas)
    por_concepto = (filtrados.groupby("concepto", as_index=False)["monto_partida"].sum()
                    .sort_values("monto_partida", ascending=False))
    if len(por_concepto) > 5:
        otros = pd.DataFrame([{"concepto": "Otros",
                               "monto_partida": por_concepto.iloc[5:]["monto_partida"].sum()}])
        por_concepto_plot = pd.concat([por_concepto.head(5), otros], ignore_index=True)
    else:
        por_concepto_plot = por_concepto.copy()
    total_conceptos = por_concepto_plot["monto_partida"].sum()
    por_concepto_plot["pct"] = (por_concepto_plot["monto_partida"] / total_conceptos * 100
                                if total_conceptos else 0)
    por_concepto_plot["etiqueta"] = por_concepto_plot.apply(
        lambda r: f"${r['monto_partida']:,.0f} ({r['pct']:.1f}%)", axis=1)
    fig_concepto = go.Figure(go.Bar(
        x=por_concepto_plot["monto_partida"], y=por_concepto_plot["concepto"],
        orientation="h",
        marker_color=[GRIS if c == "Otros" else PURPLE for c in por_concepto_plot["concepto"]],
        text=por_concepto_plot["etiqueta"], textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Monto: $%{x:,.2f}<extra></extra>",
    ))
    fig_concepto.update_layout(title="Ingresos por concepto (Top 5 + Otros)",
                               xaxis_title="", yaxis_title="", showlegend=False)
    fig_concepto.update_yaxes(autorange="reversed")
    fig_concepto.update_xaxes(showticklabels=False, showgrid=False)

    # 3. Ingresos por estado de factura
    por_estado = filtrados.groupby("estado_factura", as_index=False)["monto_partida"].sum()
    fig_estado = px.bar(por_estado, x="estado_factura", y="monto_partida",
                        title="Ingresos por estado de factura",
                        labels={"estado_factura": "Estado", "monto_partida": "Monto"},
                        color="estado_factura",
                        color_discrete_map={"paid": PURPLE, "open": LAVENDER,
                                            "uncollectible": ROJO, "void": GRIS})

    for f in (fig_dia, fig_concepto, fig_estado):
        f.update_layout(**ESTILO_GRAFICA)
    fig_concepto.update_layout(margin=dict(t=50, b=30, l=20, r=130))
    fig_estado.update_layout(showlegend=False)

    pagadas = filtrados[filtrados["estado_factura"] == "paid"]
    riesgo = filtrados[filtrados["estado_factura"].isin(["open", "uncollectible"])]
    fecha_corte = (filtrados["fecha_factura"].max() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    reglas_condicionales = estilo_condicional_tabla(fecha_corte)

    return (
        f"${ingresos:,.0f}", f"{cantidad:,}", f"${promedio:,.0f}", f"{dias}",
        fig_dia, fig_concepto, fig_estado,
        resumen_cuentas(filtrados), resumen_cuentas(pagadas), resumen_cuentas(riesgo),
        reglas_condicionales, reglas_condicionales, reglas_condicionales,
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
        return vacio("Sin datos suficientes", html.Div("Se necesitan al menos 2 meses de datos."))

    etiquetas = churn["etiquetas"]
    activas, nuevas, bajas = churn["activas"], churn["nuevas"], churn["bajas"]
    retencion = churn["retencion"]

    ultimo = int(activas.iloc[-1])
    variacion = ultimo / activas.max() - 1
    bajas_prom = bajas.iloc[1:].mean()
    tasa = (bajas.iloc[1:].values / activas.iloc[:-1].values).mean()

    fig_activas = px.line(x=etiquetas, y=activas.values, markers=True, title="Cuentas activas por mes",
                          labels={"x": "Mes", "y": "Cuentas con factura"}, color_discrete_sequence=[PURPLE])
    fig_activas.update_traces(line=dict(width=3))

    fig_nb = go.Figure()
    fig_nb.add_bar(x=etiquetas, y=nuevas.values, name="Nuevas", marker_color=LAVENDER)
    fig_nb.add_bar(x=etiquetas, y=-bajas.values, name="Bajas", marker_color=ROJO)
    fig_nb.update_layout(barmode="relative", title="Cuentas nuevas y bajas por mes (30 días)", yaxis_title="Cuentas")

    fig_coh = go.Figure(go.Heatmap(
        z=retencion.values,
        x=[f"Mes {n}" for n in retencion.columns],
        y=[etiqueta_mes(i) for i in retencion.index],
        colorscale=[[0, FONDO], [1, PURPLE]], zmin=0, zmax=1,
        texttemplate="%{z:.0%}", hoverongaps=False,
    ))
    fig_coh.update_layout(title="Retención por cohorte de alta (ventana de 30 días)", xaxis_title="Meses desde la primera factura", yaxis_title="Cohorte")
    fig_coh.update_yaxes(autorange="reversed")

    for f in (fig_activas, fig_nb, fig_coh):
        f.update_layout(**ESTILO_GRAFICA)

    return f"{ultimo:,}", f"{variacion:+.0%}", f"{bajas_prom:,.0f}", f"{tasa:.1%}", fig_activas, fig_nb, fig_coh, None


# ---------------------------------------------------------------------
# Callback 4: Predicción ML, Priorización Top-K, Explicabilidad y Contraste
# ---------------------------------------------------------------------
@app.callback(
    Output("ml-kpi-evaluadas", "children"),
    Output("ml-kpi-alto-riesgo", "children"),
    Output("ml-kpi-monto-riesgo", "children"),
    Output("ml-kpi-prob-media", "children"),
    Output("grafica-importancia-ml", "figure"),
    Output("grafica-contraste-ml", "figure"),
    Output("ml-texto-hipotesis", "children"),
    Output("grafica-dist-riesgo", "figure"),
    Output("titulo-tabla-ml", "children"),
    Output("tabla-riesgo-ml", "data"),
    Input("almacen-sesion", "data"),
    Input("ml-var-contraste", "value"),
    Input("ml-slider-topk", "value"),
    Input("ml-slider-umbral", "value"),
)
def actualizar_prediccion(sesion, var_contraste, top_k, umbral_pct):
    try:
        return _actualizar_prediccion(sesion, var_contraste, top_k, umbral_pct)
    except Exception as e:
        traceback.print_exc()
        fig = go.Figure().update_layout(title=f"Error: {type(e).__name__}: {e}", **ESTILO_GRAFICA)
        return "Error", "Error", "Error", "Error", fig, fig, f"Error: {e}", fig, "Error en el cálculo", []


def _actualizar_prediccion(sesion, var_contraste, top_k, umbral_pct):
    umbral = (umbral_pct or 60) / 100.0
    top_k = int(top_k or 30)

    # 1. Gráfica de explicabilidad (coeficientes del modelo)
    if not DF_IMPORTANCIA.empty:
        fig_imp = px.bar(
            DF_IMPORTANCIA, x="Coeficiente", y="Variable", orientation="h",
            color="Direccion",
            color_discrete_map={"Aumenta riesgo": ROJO, "Reduce riesgo": VERDE},
            title="Top variables que impulsan el riesgo (mod30)",
        )
        fig_imp.update_layout(**ESTILO_GRAFICA, legend_title_text="", yaxis_title="")
    else:
        fig_imp = px.scatter(title="Coeficientes no disponibles (verifica models/modelo_churn_30d.joblib)")
        fig_imp.update_layout(**ESTILO_GRAFICA)

    # 2. Base histórica para contraste estadístico (Mann-Whitney U)
    datos = CACHE.get(sesion) if sesion else None
    if datos is not None:
        base_hist = construir_base_corte_desde_partidas(datos)
    elif BASE_CORTE_DEFAULT is not None:
        base_hist = BASE_CORTE_DEFAULT.copy()
    else:
        base_hist = pd.DataFrame()

    if not base_hist.empty:
        hist = base_hist[base_hist["es_ultimo_corte"] == 0] if "es_ultimo_corte" in base_hist.columns else base_hist
        if hist.empty:
            hist = base_hist
        if var_contraste not in hist.columns or "churn_30d" not in hist.columns:
            hist = hist.assign(**{c: 0 for c in [var_contraste, "churn_30d"] if c not in hist.columns})
        g_ret = hist[hist["churn_30d"] == 0][var_contraste].dropna()
        g_chu = hist[hist["churn_30d"] == 1][var_contraste].dropna()

        if len(g_ret) > 0 and len(g_chu) > 0:
            _, p_val = mannwhitneyu(g_ret, g_chu, alternative="two-sided")
            texto_hip = (
                f"Mediana Retenidas: {g_ret.median():,.2f} vs. Churn: {g_chu.median():,.2f} | "
                f"p-valor = {p_val:.2e} "
                f"({'Significativa' if p_val < 0.05 else 'No significativa'})."
            )
        else:
            texto_hip = "Datos insuficientes para contraste."

        df_plot = hist.copy()
        df_plot["Estado_30d"] = df_plot["churn_30d"].map({0: "Retenida (0)", 1: "Churn 30d (1)"})
        fig_box = px.box(
            df_plot, x="Estado_30d", y=var_contraste, color="Estado_30d",
            color_discrete_map={"Retenida (0)": PURPLE, "Churn 30d (1)": ROJO},
            points=False,
            title=f"Distribución de {var_contraste} por desenlace",
        )
        fig_box.update_layout(**ESTILO_GRAFICA, showlegend=False)
    else:
        texto_hip = "Sube cobros_partidas.csv para calcular el contraste histórico."
        fig_box = px.scatter(title="Sin datos históricos para contraste")
        fig_box.update_layout(**ESTILO_GRAFICA)

    # 3. Datos de scoring del último corte:
    # Si estamos en la sesión por defecto y existe HO5_Churn_Engine_Output, lo usamos directamente.
    if sesion == "default" and HO5_DEFAULT is not None and not HO5_DEFAULT.empty:
        scoring = HO5_DEFAULT.copy()
        scoring["prob_churn_30d"] = pd.to_numeric(scoring["p_churn_30d"], errors="coerce")
        scoring["valor_riesgo"] = pd.to_numeric(scoring["valor_mensual_reciente"] if "valor_mensual_reciente" in scoring.columns else pd.Series(0, index=scoring.index), errors="coerce").fillna(0)
        scoring["dias_sin_pago"] = pd.to_numeric(scoring["dias_sin_pago"] if "dias_sin_pago" in scoring.columns else pd.Series(0, index=scoring.index), errors="coerce").fillna(0)
        for _dst, _src, _def in [("plan_concepto", "plan_base_principal", "—"),
                                 ("accion_sugerida", "accion_sugerida", "Revisar cuenta"),
                                 ("canal_contacto", "canal_contacto", "Email / CS")]:
            scoring[_dst] = scoring[_src] if _src in scoring.columns else _def
    elif not base_hist.empty:
        if "prob_churn_30d" not in base_hist.columns:
            base_hist["prob_churn_30d"] = predecir_prob(base_hist, fallback=np.full(len(base_hist), 0.5))
        scoring = base_hist[base_hist["corte"] == base_hist["corte"].max()].copy()
        scoring["valor_riesgo"] = scoring["monto_prev"]
        scoring["dias_sin_pago"] = scoring["dias_desde_ultimo_pago"]
        scoring["plan_concepto"] = scoring["concepto_principal"]
        scoring["accion_sugerida"] = np.where(
            scoring["prob_churn_30d"] >= umbral, "Contacto proactivo CS", "Monitoreo"
        )
        scoring["canal_contacto"] = np.where(
            scoring["prob_churn_30d"] >= umbral, "Llamada / WhatsApp", "Email"
        )
    else:
        fig_vacio = px.scatter(title="Sin datos de scoring disponibles")
        return "—", "—", "—", "—", fig_imp, fig_box, texto_hip, fig_vacio, "Sin datos", []

    # KPIs dinámicos con Top-K y Umbral
    n_eval = len(scoring)
    alto_riesgo = scoring[scoring["prob_churn_30d"] >= umbral]
    n_alto = len(alto_riesgo)
    prob_media = scoring["prob_churn_30d"].mean()

    top_riesgo = scoring.sort_values("prob_churn_30d", ascending=False).head(top_k).copy()
    monto_topk = top_riesgo["valor_riesgo"].sum()

    # Histograma con línea de umbral interactiva
    fig_hist = px.histogram(
        scoring, x="prob_churn_30d", nbins=25,
        title="Distribución de Probabilidad Predicha de Churn (Último corte activo)",
        labels={"prob_churn_30d": "Probabilidad de Churn a 30 días"},
        color_discrete_sequence=[PURPLE],
    )
    fig_hist.add_vline(
        x=umbral, line_dash="dash", line_color=ROJO,
        annotation_text=f"Umbral ({umbral_pct}%)"
    )
    fig_hist.update_layout(**ESTILO_GRAFICA)

    # Preparar tabla Top-K
    top_riesgo["prob_pct"] = (top_riesgo["prob_churn_30d"] * 100).round(1).astype(str) + "%"
    top_riesgo["nivel_riesgo"] = np.where(
        top_riesgo["prob_churn_30d"] >= umbral, "Alto",
        np.where(top_riesgo["prob_churn_30d"] >= max(umbral - 0.25, 0.20), "Medio", "Bajo")
    )
    top_riesgo["valor_riesgo"] = top_riesgo["valor_riesgo"].round(2)

    columnas_disp = [c["id"] for c in COLUMNAS_TABLA_ML if c["id"] in top_riesgo.columns]
    registros_tabla = top_riesgo[columnas_disp].to_dict("records")
    titulo_tabla = f"Top {min(top_k, n_eval)} Cuentas Prioritarias por Riesgo de Churn (Umbral ≥ {umbral_pct}%)"

    return (
        f"{n_eval:,}",
        f"{n_alto:,} ({(n_alto / n_eval if n_eval else 0):.0%})",
        f"${monto_topk:,.0f}",
        f"{prob_media:.1%}",
        fig_imp,
        fig_box,
        texto_hip,
        fig_hist,
        titulo_tabla,
        registros_tabla,
    )


# ---------------------------------------------------------------------
# Callback 5: Simulador interactivo "What-If" con mod30
# ---------------------------------------------------------------------
@app.callback(
    Output("sim-resultado", "children"),
    Input("sim-dias", "value"),
    Input("sim-pagos", "value"),
    Input("sim-prop-paid", "value"),
    Input("sim-monto", "value"),
    Input("sim-moneda", "value"),
    Input("sim-descuento", "value"),
    Input("ml-slider-umbral", "value"),
)
def simular_riesgo(dias, pagos, prop_paid, monto, moneda, descuento, umbral_pct):
    try:
        return _simular_riesgo(dias, pagos, prop_paid, monto, moneda, descuento, umbral_pct)
    except Exception as e:
        traceback.print_exc()
        return html.P(f"Error en simulador: {type(e).__name__}: {e}", style={"color": ROJO})


def _simular_riesgo(dias, pagos, prop_paid, monto, moneda, descuento, umbral_pct):
    monto = float(monto or 0)
    umbral = (umbral_pct or 60) / 100.0
    fila = pd.DataFrame([{
        "pagos_prev": pagos,
        "monto_prev": monto,
        "prop_paid_prev": prop_paid,
        "prop_prorrateo_prev": 0.0,
        "tuvo_descuento_prev": descuento,
        "dias_desde_ultimo_pago": dias,
        "racha_meses_pagados": min(pagos, 12),
        "moneda_principal": moneda,
        "concepto_principal": "plan_base",
    }])

    dias = dias or 0
    pagos = pagos or 1
    prop_paid = 1.0 if prop_paid is None else prop_paid
    prob_aprox = float(1 / (1 + np.exp(-(0.06 * (dias - 25) - 0.15 * pagos + 1.5 * (1 - prop_paid)))))
    if ARTEFACTO_MODELO is not None:
        prob = float(predecir_prob(fila, fallback=np.array([prob_aprox]))[0])
    else:
        prob = prob_aprox

    if prob >= umbral:
        color, etiqueta = ROJO, "RIESGO ALTO DE ABANDONO"
    elif prob >= max(umbral - 0.25, 0.20):
        color, etiqueta = AMBAR, "RIESGO MODERADO"
    else:
        color, etiqueta = VERDE, "CUENTA SALUDABLE (BAJO RIESGO)"

    return [
        html.P("Probabilidad estimada de churn en los próximos 30 días:",
               style={"margin": "0", "fontSize": "13px", "color": "#475569"}),
        html.H2(f"{prob:.1%}", style={"margin": "6px 0", "color": color, "fontSize": "34px"}),
        html.Span(etiqueta, style={
            "backgroundColor": color, "color": BLANCO, "padding": "4px 12px",
            "borderRadius": "12px", "fontSize": "12px", "fontWeight": "700"
        }),
    ]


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