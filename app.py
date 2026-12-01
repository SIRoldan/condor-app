import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import pytz

st.set_page_config(page_title="Condor | Finca Santa Elena", layout="wide")
st.title("🦅 Condor: Simulador de Paridad FOB y Trazabilidad")

# 1. Identificación de la Negociación
st.sidebar.markdown("### 🏷️ Datos de la Transacción")
codigo_lote = st.sidebar.text_input("Código del Lote", value="LOTE-001")
nombre_cliente = st.sidebar.text_input("Nombre del Cliente", value="Cliente / Tostador")

# 2. Vectores Macroeconómicos
st.sidebar.markdown("### 📈 Mercado y Divisas")
ice_nyse = st.sidebar.number_input("ICE C-Contract (USD/lb)", value=2.15, step=0.01, format="%.2f")
prima_colombia = st.sidebar.number_input("Prima Suave Col. en NYSE (USD/lb)", value=0.40, step=0.01, format="%.2f")
trm = st.sidebar.number_input("TRM (COP/USD)", value=3137.0, step=10.0)

# 3. Costos y Factores de Rendimiento (FR)
st.sidebar.markdown("### ⚖️ Costo de Carga y Rendimientos")
costo_carga = st.sidebar.number_input("Costo de la Carga 125kg (COP)", value=2200000.0, step=50000.0)
fr_lavado = st.sidebar.number_input("FR Lavado (kg)", value=94.0, step=1.0)
fr_especialidad = st.sidebar.number_input("FR Especialidad (kg)", value=165.0, step=1.0)

# 4. Márgenes Objetivo
st.sidebar.markdown("### 🎯 Objetivos de Margen")
margen_lavado = st.sidebar.number_input("Margen Lavado Comercial (%)", value=15.0, step=1.0) / 100
margen_especialidad = st.sidebar.number_input("Margen Especialidad (%)", value=45.0, step=1.0) / 100

# 5. Ecuaciones de Estado Financiero
costo_base_lb = (costo_carga / trm) / (125 * 2.20462)
costo_ajustado_esp = costo_base_lb * (fr_especialidad / fr_lavado)

precio_fob_lav = costo_base_lb * (1 + margen_lavado)
precio_fob_esp = costo_ajustado_esp * (1 + margen_especialidad)

# Break-even y Márgenes
be_ice_lavado = costo_base_lb - prima_colombia
be_fob_esp = costo_ajustado_esp

precio_mercado_lavado = ice_nyse + prima_colombia
margen_neto_lavado = precio_mercado_lavado - costo_base_lb
rentabilidad_lavado_pct = (margen_neto_lavado / costo_base_lb) * 100

margen_neto_esp = precio_fob_esp - costo_ajustado_esp
rentabilidad_esp_pct = (margen_neto_esp / costo_ajustado_esp) * 100

# 6. Despliegue de Resultados y Puntos de Equilibrio (HUD)
st.markdown(f"**Negociación actual:** `{codigo_lote}` | **Cliente:** `{nombre_cliente}`")
st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.markdown("### ☕ MODELO A: Café Lavado (Comercial)")
    st.metric(label="Costo Base Exportable", value=f"${costo_base_lb:.4f} USD/lb")
    st.metric(label="Precio Paridad (ICE + Prima)", value=f"${precio_mercado_lavado:.4f} USD/lb")
    st.metric(
        label="Margen Neto Absoluto", 
        value=f"${margen_neto_lavado:.4f} USD/lb", 
        delta=f"Rentabilidad: {rentabilidad_lavado_pct:.2f}%",
        delta_color="normal" if rentabilidad_lavado_pct >= 0 else "inverse"
    )
    st.info(f"Punto de Equilibrio (ICE Mínimo): ${be_ice_lavado:.4f} USD/lb")

with col2:
    st.markdown("### ⭐ MODELO B: Café de Especialidad (SCA 85+)")
    st.metric(label="Costo Ajustado (Masa FR)", value=f"${costo_ajustado_esp:.4f} USD/lb")
    st.metric(label="Precio Sugerido Venta FOB", value=f"${precio_fob_esp:.4f} USD/lb")
    st.metric(
        label="Margen Neto Absoluto", 
        value=f"${margen_neto_esp:.4f} USD/lb", 
        delta=f"Rentabilidad: {rentabilidad_esp_pct:.2f}%"
    )
    st.info(f"Punto de Equilibrio (Piso FOB): ${be_fob_esp:.4f} USD/lb")

# 7. Gráfico Reactivo
st.markdown("---")
rango_ice = [1.50 + x * (3.50 - 1.50) / 99 for x in range(100)]
curva_margen_lavado = [(p + prima_colombia) - costo_base_lb for p in rango_ice]

fig = go.Figure()
fig.add_trace(go.Scatter(x=rango_ice, y=curva_margen_lavado, mode='lines', name='Margen Lavado vs ICE', line=dict(color='#1f77b4', width=3)))
fig.add_trace(go.Scatter(x=rango_ice, y=[0]*100, mode='lines', name='Break-even (Punto 0)', line=dict(color='red', width=2, dash='dash')))
fig.add_trace(go.Scatter(x=rango_ice, y=[margen_neto_esp]*100, mode='lines', name='Margen Especialidad Sugerido', line=dict(color='#2ca02c', width=3)))
fig.add_trace(go.Scatter(x=[ice_nyse], y=[margen_neto_lavado], mode='markers', name='ICE Actual', marker=dict(color='black', size=12, symbol='x')))

fig.update_layout(
    title='Superficie de Rentabilidad Financiera',
    xaxis_title='Cotización ICE NYSE (USD/lb)',
    yaxis_title='Margen Neto (USD/lb)',
    template='plotly_white',
    hovermode='x unified',
    height=420
)
st.plotly_chart(fig, use_container_width=True)

# 8. Módulo de Trazabilidad (Exportación CSV Internacional)
st.markdown("---")
zona_horaria = pytz.timezone('America/Bogota')
timestamp_actual = datetime.now(zona_horaria).strftime("%Y-%m-%d %H:%M:%S")

df_trazabilidad = pd.DataFrame({
    "Timestamp": [timestamp_actual],
    "Codigo_Lote": [codigo_lote],
    "Nombre_Cliente": [nombre_cliente],
    "ICE_NYSE_USD_lb": [ice_nyse],
    "Prima_Colombia_USD_lb": [prima_colombia],
    "TRM_COP_USD": [trm],
    "Costo_Carga_Simulado_COP": [costo_carga],
    "FR_Lavado_kg": [fr_lavado],
    "FR_Especialidad_kg": [fr_especialidad],
    "Costo_Base_Exportable_USD_lb": [round(costo_base_lb, 4)],
    "BreakEven_ICE_Lavado_USD_lb": [round(be_ice_lavado, 4)],
    "Margen_Neto_Lavado_USD_lb": [round(margen_neto_lavado, 4)],
    "Rentabilidad_Lavado_%": [round(rentabilidad_lavado_pct, 2)],
    "Costo_Ajustado_Esp_USD_lb": [round(costo_ajustado_esp, 4)],
    "Precio_Sugerido_FOB_Esp_USD_lb": [round(precio_fob_esp, 4)],
    "Margen_Neto_Esp_USD_lb": [round(margen_neto_esp, 4)],
    "Rentabilidad_Esp_%": [round(rentabilidad_esp_pct, 2)]
})

# Formato internacional: separado por comas
csv_buffer = df_trazabilidad.to_csv(index=False, sep=',')

st.download_button(
    label=f"📥 Exportar Trazabilidad de Negociación: {codigo_lote} (CSV)",
    data=csv_buffer,
    file_name=f"trazabilidad_{codigo_lote}_{datetime.now(zona_horaria).strftime('%Y%m%d_%H%M')}.csv",
    mime="text/csv"
)