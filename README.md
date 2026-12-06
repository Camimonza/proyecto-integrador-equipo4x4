# LeadSales Churn Engine · Equipo Análisis 4x4

Proyecto integrador de TI3008C (grupo 601). El objetivo es anticipar qué cuentas de LeadSales están en riesgo de cancelar y ayudar a decidir a cuáles atender primero.

El repositorio contiene:

- el notebook de análisis y modelado (Churn Engine);
- el modelo entrenado de churn a 30 días;
- un dashboard en Dash para consultar cobranza, churn histórico y riesgo por cuenta;
- los datos de trabajo.

## Equipo

| Integrante | Matrícula |
|---|---|
| Valentina Marin Chiapa | A01707071 |
| Camila Montes Mendoza | A01711688 |
| Juan Pablo Sepúlveda Rodríguez | A01706779 |
| Sergio José Rodríguez Gómez | A01707113 |

## Estructura del repositorio

```
proyecto-integrador-equipo4x4/
├── Churn Engine/
│   ├── Evidencia4_Aprendizaje_Automatico_Analisis4x4 (3).ipynb   Notebook principal
│   ├── out/          Salidas de la línea base del Churn Engine (tablas y gráficas)
│   ├── salidas/      Matrices de características generadas en la preparación de datos
│   └── salidas_ml/   Resultados de los modelos (gráficas y calificación de cartera)
├── dash/
│   ├── app1.py       Dashboard principal
│   └── minimo.py     Ejemplo mínimo de callback en Dash
├── datos/            Datos de entrada y salidas que usa el dashboard
├── models/
│   └── modelo_churn_30d.joblib   Modelo de churn a 30 días
├── docs/             Documentación (sin contenido por ahora)
├── requirements.txt
└── .gitignore
```

## Datos

La carpeta `datos/` incluye:

| Archivo | Contenido |
|---|---|
| `perfil_cuentas.csv` | Datos generales de cada cuenta |
| `panel_mensual.csv` | Actividad de cada cuenta por mes |
| `cancelaciones.csv` | Formularios de cancelación |
| `facturacion_eventos.csv` | Eventos de facturación |
| `cobros_partidas.csv` | Partidas de cobro (lo usa el dashboard) |
| `historial_canales_eventos.csv` | Conexión y desconexión de canales (por ejemplo, WhatsApp) |
| `tickets_tiempos.csv` | Tiempos de atención de tickets de soporte |
| `soporte_intercom.json` | Conversaciones de soporte |
| `intervenciones_kam.csv` | Intervenciones del equipo KAM |
| `resultado_intervencion_por_cuenta.csv` | Resultado de las intervenciones por cuenta |
| `base_cuenta_corte.csv` | Base cuenta × corte que se usa para entrenar los modelos (la genera el notebook) |
| `HO5_Churn_Engine_Output_2026-10-31.csv` | Salida del Churn Engine al corte del 31-oct-2026 (la genera el notebook) |
| `scores_bi_2026-10-31.csv` | Calificación de riesgo de la cartera para el dashboard (la genera el notebook) |

Los archivos `datos/conversaciones_clientes.json` y `datos/reuniones_samu.json` **no se suben al repositorio**: están excluidos en `.gitignore`. Para correr el notebook completo, cada integrante debe copiarlos a `datos/` en su computadora.

## Instalación

Se recomienda usar un entorno virtual:

```bash
python -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Para correr el notebook también se necesitan `statsmodels` y `lifelines`, que no están en `requirements.txt`:

```bash
pip install statsmodels lifelines
```

## Cómo usar el dashboard

Desde la raíz del repositorio:

```bash
cd dash
python app1.py
```

Después abre http://127.0.0.1:8052 en el navegador.

Al arrancar, el dashboard busca solo los archivos que necesita en `datos/` (o `data/`) y en `models/`:

- `cobros_partidas.csv`, para cobranza y churn histórico;
- `HO5_Churn_Engine_Output_2026-10-31.csv` o, si no lo encuentra, `scores_bi_2026-10-31.csv`, para el riesgo por cuenta;
- `base_cuenta_corte.csv`;
- `models/modelo_churn_30d.joblib`, para la importancia de las variables.

Si no encuentra `cobros_partidas.csv`, se puede subir desde el cuadro **Datos** de la barra lateral. Ahí también se descarga una plantilla con el formato esperado.

Tiene tres pestañas:

1. **Cobranza:** ingresos por día, por concepto y por estado de factura, y la tabla de cuentas pagadas y en riesgo.
2. **Churn histórico:** cuentas activas por mes, altas y bajas, y retención por cohorte.
3. **Riesgo y predicción (ML):** distribución de la probabilidad de churn, variables que más pesan en el modelo y contraste histórico entre cuentas que se quedaron y que se fueron.

El archivo `minimo.py` es solo un ejemplo de callback y corre en http://127.0.0.1:8051 con `python minimo.py`.

## Cómo correr el notebook

1. Abre `Churn Engine/Evidencia4_Aprendizaje_Automatico_Analisis4x4 (3).ipynb` con Jupyter o VS Code, desde la carpeta `Churn Engine/`.
2. El notebook lee los datos de `../datos`. Al inicio revisa que estén todos los archivos que necesita y, si falta alguno, se detiene y dice cuál.
3. Al ejecutarse completo, genera:
   - gráficas y tablas en `out/`, `salidas/` y `salidas_ml/`;
   - `base_cuenta_corte.csv` en `datos/`;
   - el modelo en `models/modelo_churn_30d.joblib`.

Contenido del notebook:

1. Contexto del reto y vinculación metodológica
2. Preprocesamiento e ingeniería de características (EDA, limpieza, integración y control de fuga de datos)
3. Implementación y ajuste de modelos supervisados y no supervisados
4. Evaluación de rendimiento y validación de hipótesis
5. Implicaciones de negocio y especificación para BI
6. Conclusiones del equipo y conclusiones individuales

## Notas

- La validación de los modelos es temporal: se entrena con meses anteriores y se prueba con cortes que el modelo no vio. Así se evita usar información del futuro.
- El modelo ordena las cuentas por riesgo, pero no mide el efecto de una intervención. Para saber si una acción reduce el churn, hace falta un piloto con grupo de comparación.
