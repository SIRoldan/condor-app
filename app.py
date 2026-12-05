import streamlit as st
import pandas as pd
import requests
import yfinance as yf
from fpdf import FPDF
from datetime import datetime
import pytz

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Condor Café | Café Roldán", page_icon="🦅", layout="wide")

# --- 1. CONTROL DE ACCESO (AUTENTICACIÓN) ---
def verificar_acceso():
    if "autenticado" not in st.session_state:
        st.session_state.autenticado = False
        st.session_state.usuario_actual = ""

    if not st.session_state.autenticado:
        st.title("🦅 Condor Café — Acceso Restringido")
        st.markdown("Sistema de Inteligencia Comercial y Pricing | **Café Roldán — Finca Santa Elena**")
        
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            with st.form("login_form"):
                usuario = st.text_input("Usuario").strip().lower()
                clave = st.text_input("Contraseña", type="password")
                submit = st.form_submit_button("Ingresar al Simulador")
                
                if submit:
                    # Usuarios autorizados configurados en st.secrets o respaldo local
                    usuarios_validos = st.secrets.get("usuarios", {
                        "samuel": "condor2026",
                        "paula": "roldan2026",
                        "isabela": "citara2026"
                    })
                    if usuario in usuarios_validos and usuarios_validos[usuario] == clave:
                        st.session_state.autenticado = True
                        st.session_state.usuario_actual = usuario.capitalize()
                        st.rerun()
                    else:
                        st.error("Usuario o contraseña incorrectos. Acceso denegado.")
        st.stop()

verificar_acceso()

# --- 2. CAPTURA DE DATOS EN TIEMPO REAL ---
@st.cache_data(ttl=1800) # Actualiza cada 30 minutos
def obtener_datos_mercado():
    # TRM Banco de la República (Datos Abiertos Colombia)
    trm_val = 4150.0
    fuente_trm = "Respaldo Manual"
    try:
        resp = requests.get("https://www.datos.gov.co/resource/32sa-8pi3.json?$limit=1&$order=vigenciahasta DESC", timeout=5)
        if resp.status_code == 200 and len(resp.json()) > 0:
            trm_val = float(resp.json()[0]["valor"])
            fuente_trm = "Banco de la República (Tiempo Real)"
    except Exception:
        pass

    # Contrato C ICE NYSE (Yahoo Finance KC=F en USc/lb -> USD/lb)
    contrato_c_val = 2.60
    fuente_ice = "Respaldo Manual"
    try:
        ticker = yf.Ticker("KC=F")
        hist = ticker.history(period="1d")
        if not hist.empty:
            contrato_c_val = round(float(hist["Close"].iloc[-1]) / 100.0, 4)
            fuente_ice = "ICE NYSE (Tiempo Real)"
    except Exception:
        pass

    return trm_val, fuente_trm, contrato_c_val, fuente_ice

trm_auto, fuente_trm, contrato_c_auto, fuente_ice = obtener_datos_mercado()

# --- ENCABEZADO ---
col_head1, col_head2 = st.columns([4, 1])
with col_head1:
    st.title("🦅 Condor Café — Simulador Comercial")
    st.caption(f"Ejecutivo activo: **{st.session_state.usuario_actual}** | Café Roldán — Finca Santa Elena")
with col_head2:
    if st.button("Cerrar Sesión"):
        st.session_state.autenticado = False
        st.rerun()

# --- 3. BARRA LATERAL: VECTORES DE MERCADO Y FINANCIEROS ---
st.sidebar.header("📊 Vectores Paramétricos")

st.sidebar.subheader("1. Mercado Internacional y Divisas")
contrato_c = st.sidebar.number_input(f"Contrato C Base (USD/lb) [{fuente_ice}]", value=contrato_c_auto, step=0.01, format="%.4f")
prima_colombia_nyse = st.sidebar.number_input("Prima Suaves Colombianos FNC (USD/lb)", value=0.25, step=0.01, format="%.4f")
trm = st.sidebar.number_input(f"TRM (COP/USD) [{fuente_trm}]", value=trm_auto, step=10.0, format="%.2f")

st.sidebar.subheader("2. Mercado Local (Ciudad Bolívar)")
precio_cooperandes = st.sidebar.number_input("Referencia Cooperandes Factor 94 (COP/carga)", value=2450000.0, step=10000.0, format="%.0f", help="Solo referencia visual. No entra en el cálculo.")
precio_plaza = st.sidebar.number_input("Precio Comercial en Plaza (COP/carga)", value=2450000.0, step=10000.0, format="%.0f")
prima_caficultor_cop = st.sidebar.number_input("Prima al Caficultor (COP/carga 125 kg)", value=150000.0, step=10000.0, format="%.0f")

st.sidebar.subheader("3. Logística y Costos Financieros")
cle = st.sidebar.number_input("Costos Logísticos Exportación - CLE (USD/lb)", value=0.25, step=0.01, format="%.4f")
volumen_kg = st.sidebar.number_input("Volumen Negociado (kg café verde)", value=5000.0, step=100.0, format="%.1f")
tasa_interes = st.sidebar.number_input("Tasa Interés Mensual (%)", value=2.0, step=0.1, format="%.2f") / 100.0
meses_fin = st.sidebar.number_input("Meses de Financiación", value=1.0, step=0.5, format="%.1f")

# --- FUNCIÓN GENERADORA DE SIMULADOR POR PROCESO ---
def renderizar_simulador(nombre_proceso, factor_defecto, key_prefix):
    st.subheader(f"Simulador: {nombre_proceso}")
    
    # Parámetros del lote
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        factor = st.number_input("Factor de Rendimiento (kg)", value=float(factor_defecto), step=1.0, key=f"{key_prefix}_fr")
    with c2:
        humedad = st.number_input("Humedad del Café (%)", value=10.8, step=0.1, format="%.1f", key=f"{key_prefix}_hr")
    with c3:
        rent_esc2_pct = st.number_input("Utilidad Deseada Escenario 2 (%)", value=20.0, step=1.0, format="%.1f", key=f"{key_prefix}_rent") / 100.0
    with c4:
        # Equivalente Prima al Caficultor en USD/lb y USc/lb según el factor del lote
        lb_por_saco = 70.0 * 2.20462 # 154.3234 lb
        prima_caf_usd_lb = ((prima_caficultor_cop / 125.0) * factor) / (trm * lb_por_saco)
        prima_caf_usc_lb = prima_caf_usd_lb * 100.0
        st.metric("Prima al Caficultor", f"{prima_caf_usc_lb:.2f} USc/lb", f"${prima_caficultor_cop:,.0f} COP/carga")

    # Cálculos estructurales
    lb_por_kg = 2.20462
    lb_por_saco = 70.0 * lb_por_kg # 154.3234
    volumen_lb = volumen_kg * lb_por_kg

    # Paridad Bolsa (NYSE + Prima Colombia)
    paridad_bolsa = contrato_c + prima_colombia_nyse

    # Costo Base Café Verde Escenario 1 (Referencia Cooperandes)
    costo_base_ref = ((precio_cooperandes / 125.0) * factor) / (trm * lb_por_saco)

    # Costo Base Café Verde Escenario 2 (Plaza + Prima Caficultor)
    costo_carga_real = precio_plaza + prima_caficultor_cop
    costo_base_real = ((costo_carga_real / 125.0) * factor) / (trm * lb_por_saco)

    # Diferencia Bolsa vs Costo Base Carga
    dif_bolsa_vs_ref = paridad_bolsa - costo_base_ref
    dif_bolsa_vs_real = paridad_bolsa - costo_base_real

    # Costos Financieros (sobre el costo base del café verde)
    costo_fin_esc1_lb = costo_base_ref * tasa_interes * meses_fin
    costo_fin_esc2_lb = costo_base_real * tasa_interes * meses_fin
    costo_fin_esc2_total_usd = costo_fin_esc2_lb * volumen_lb

    # Escenario 1 (Automático: Paridad Mercado + CLE con 20% + Costo Financiero al final)
    rent_esc1_pct = 0.20
    precio_venta_esc1 = ((paridad_bolsa + cle) * (1.0 + rent_esc1_pct)) + costo_fin_esc1_lb
    utilidad_esc1_usd_lb = (paridad_bolsa + cle) * rent_esc1_pct

    # Escenario 2 (Editable: Costo Base Real + CLE con % Utilidad Editable + Costo Financiero al final)
    precio_venta_esc2 = ((costo_base_real + cle) * (1.0 + rent_esc2_pct)) + costo_fin_esc2_lb
    utilidad_esc2_usd_lb = (costo_base_real + cle) * rent_esc2_pct
    utilidad_esc2_usc_lb = utilidad_esc2_usd_lb * 100.0

    # Diferencia entre Escenario 2 y Escenario 1
    dif_escenarios_lb = precio_venta_esc2 - precio_venta_esc1
    dif_escenarios_total_usd = dif_escenarios_lb * volumen_lb

    st.markdown("---")
    # Despliegue de Indicadores Clave
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Costo Base Verde (Plaza + Prima)", f"${costo_base_real:.4f} USD/lb", f"Ref. Cooperandes: ${costo_base_ref:.4f}")
    m2.metric("Paridad Bolsa (NYSE + Prima Col)", f"${paridad_bolsa:.4f} USD/lb", f"Dif. vs Plaza: ${dif_bolsa_vs_real:+.4f} USD/lb")
    m3.metric("Costo Financiero Lote", f"${costo_fin_esc2_lb:.4f} USD/lb", f"Total: ${costo_fin_esc2_total_usd:,.2f} USD")
    m4.metric("Diferencia Escenario 2 vs 1", f"${dif_escenarios_lb:+.4f} USD/lb", f"Total Lote: ${dif_escenarios_total_usd:+,.2f} USD")

    # Comparativa Lado a Lado de Escenarios
    col_esc1, col_esc2 = st.columns(2)
    with col_esc1:
        st.info(f"""
        **📌 ESCENARIO 1: AUTOMÁTICO (Referencia Mercado)**
        * **Base:** Paridad Bolsa (${paridad_bolsa:.4f}) + CLE (${cle:.4f})
        * **Rentabilidad Fija:** 20.0% (${utilidad_esc1_usd_lb:.4f} USD/lb)
        * **Costo Financiero Sumado:** ${costo_fin_esc1_lb:.4f} USD/lb
        * **Diferencia Bolsa vs Cooperandes:** ${dif_bolsa_vs_ref:+.4f} USD/lb
        * **Precio de Venta Escenario 1:** **`${precio_venta_esc1:.4f} USD/lb`**
        """)

    with col_esc2:
        st.success(f"""
        **🎯 ESCENARIO 2: EDITABLE (Negociación Real en Plaza)**
        * **Base:** Costo Verde Real (${costo_base_real:.4f}) + CLE (${cle:.4f})
        * **Utilidad Aplicada:** {rent_esc2_pct*100:.1f}% (**{utilidad_esc2_usc_lb:.2f} USc/lb** / ${utilidad_esc2_usd_lb:.4f} USD/lb)
        * **Costo Financiero Sumado:** ${costo_fin_esc2_lb:.4f} USD/lb
        * **Diferencia Bolsa vs Plaza+Prima:** ${dif_bolsa_vs_real:+.4f} USD/lb
        * **Precio de Venta:** **`${precio_venta_esc2:.4f} USD/lb`** (Valor Total: **${precio_venta_esc2 * volumen_lb:,.2f} USD**)
        """)

    # --- SECCIÓN DE COTIZACIÓN PDF PARA EL CLIENTE Y TRAZABILIDAD ---
    st.markdown("---")
    st.subheader("📄 Generación de Oferta Comercial (PDF) y Trazabilidad")
    
    with st.expander("Completar datos del lote para el PDF del cliente", expanded=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            cliente_empresa = st.text_input("Nombre de la Empresa del Cliente", value="Tostaduría Internacional", key=f"{key_prefix}_cli")
            codigo_lote = st.text_input("Código del Lote", value="FSE-2026-01", key=f"{key_prefix}_lote")
            variedad = st.text_input("Variedad", value="Caturra / Castillo", key=f"{key_prefix}_var")
        with f2:
            origen = st.text_input("Origen", value="Ciudad Bolívar, Antioquia - Colombia", key=f"{key_prefix}_ori")
            vigencia = st.text_input("Vigencia de la Oferta", value="48 horas", key=f"{key_prefix}_vig")
            precio_ofertado = st.number_input("Precio Ofertado al Cliente (USD/lb)", value=round(precio_venta_esc2, 4), step=0.01, format="%.4f", key=f"{key_prefix}_poferta")
        with f3:
            ejecutivo_nombre = st.text_input("Ejecutivo Comercial", value=st.session_state.usuario_actual, key=f"{key_prefix}_ejec")
            ejecutivo_contacto = st.text_input("Contacto / Correo", value="comercial@caferoldan.com", key=f"{key_prefix}_cont")

    # Función para construir PDF limpio para el cliente (sin costos internos)
    def crear_pdf_cliente():
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, "CAFE ROLDAN - FINCA SANTA ELENA", ln=True, align="C")
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 6, "Oferta Comercial de Cafe Verde de Especialidad", ln=True, align="C")
        pdf.ln(8)

        zona = pytz.timezone("America/Bogota")
        fecha_str = datetime.now(zona).strftime("%Y-%m-%d %H:%M")

        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 8, f"Fecha de Emision: {fecha_str} (COT)   |   Vigencia: {vigencia}", ln=True)
        pdf.cell(0, 8, f"Cliente: {cliente_empresa}", ln=True)
        pdf.ln(4)

        # Tabla de especificaciones del lote
        datos_tabla = [
            ("Codigo del Lote", codigo_lote),
            ("Origen", origen),
            ("Proceso", nombre_proceso),
            ("Variedad", variedad),
            ("Factor de Rendimiento", f"{factor:.0f} kg"),
            ("Humedad (HR)", f"{humedad:.1f} %"),
            ("Volumen Ofertado", f"{volumen_kg:,.1f} kg ({volumen_lb:,.1f} lb)"),
            ("Precio Ofertado", f"USD ${precio_ofertado:.4f} / lb"),
        ]

        for etiqueta, valor in datos_tabla:
            pdf.set_font("Arial", "B", 11)
            pdf.cell(70, 9, f" {etiqueta}:", border=1)
            pdf.set_font("Arial", "", 11)
            pdf.cell(120, 9, f" {valor}", border=1, ln=True)

        pdf.ln(10)
        pdf.set_font("Arial", "I", 10)
        pdf.multi_cell(0, 6, "Nota: Esta cotizacion corresponde exclusivamente a las especificaciones fisicas y sensoriales descritas para el lote indicado. Sujeta a confirmacion de disponibilidad al momento del cierre.")
        pdf.ln(8)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(0, 6, f"Atentamente, {ejecutivo_nombre} | {ejecutivo_contacto}", ln=True)

        return bytes(pdf.output())

    b1, b2 = st.columns(2)
    with b1:
        pdf_bytes = crear_pdf_cliente()
        st.download_button(
            label="📄 Descargar Oferta Comercial para Cliente (PDF)",
            data=pdf_bytes,
            file_name=f"Oferta_{codigo_lote}_{cliente_empresa.replace(' ', '_')}.pdf",
            mime="application/pdf",
            key=f"{key_prefix}_btn_pdf"
        )

    with b2:
        zona = pytz.timezone("America/Bogota")
        df_traza = pd.DataFrame([{
            "Fecha_Hora": datetime.now(zona).strftime("%Y-%m-%d %H:%M:%S"),
            "Ejecutivo": ejecutivo_nombre,
            "Cliente": cliente_empresa,
            "Codigo_Lote": codigo_lote,
            "Proceso": nombre_proceso,
            "Variedad": variedad,
            "Origen": origen,
            "Humedad_%": humedad,
            "Factor_Rendimiento": factor,
            "Volumen_kg": volumen_kg,
            "Contrato_C_USD_lb": contrato_c,
            "Prima_Colombia_NYSE_USD_lb": prima_colombia_nyse,
            "TRM": trm,
            "Ref_Cooperandes_COP": precio_cooperandes,
            "Precio_Plaza_COP": precio_plaza,
            "Prima_Caficultor_COP": prima_caficultor_cop,
            "Prima_Caficultor_USc_lb": round(prima_caf_usc_lb, 2),
            "CLE_USD_lb": cle,
            "Tasa_Interes_Mensual_%": tasa_interes * 100,
            "Meses_Financiacion": meses_fin,
            "Costo_Base_Verde_USD_lb": round(costo_base_real, 4),
            "Costo_Financiero_USD_lb": round(costo_fin_esc2_lb, 4),
            "Precio_Venta_Esc1_Auto_USD_lb": round(precio_venta_esc1, 4),
            "Precio_Venta_Esc2_Edit_USD_lb": round(precio_venta_esc2, 4),
            "Precio_Final_Ofertado_USD_lb": precio_ofertado,
            "Diferencia_Bolsa_vs_Carga_USD_lb": round(dif_bolsa_vs_real, 4)
        }])
        st.download_button(
            label="📥 Descargar Registro Interno de Trazabilidad (CSV)",
            data=df_traza.to_csv(index=False, sep=","),
            file_name=f"Trazabilidad_{codigo_lote}.csv",
            mime="text/csv",
            key=f"{key_prefix}_btn_csv"
        )

# --- PESTAÑAS DE SIMULACIÓN ---
tab_lavados, tab_naturales = st.tabs(["☕ Cafés Lavados", "🍒 Cafés Naturales / Honeys"])

with tab_lavados:
    renderizar_simulador("Café Lavado", 94.0, "lav")

with tab_naturales:
    renderizar_simulador("Café Natural / Honey", 150.0, "nat")
