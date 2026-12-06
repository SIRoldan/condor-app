import streamlit as st
import pandas as pd
import requests
import yfinance as yf
from fpdf import FPDF
from datetime import datetime
import pytz
import os

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Condor Café | CIR Agro - Café Roldán", page_icon="🦅", layout="wide")

LOGO_PATH = "logo_ciragro.png"

# --- 1. CONTROL DE ACCESO (AUTENTICACIÓN) ---
def verificar_acceso():
    if "autenticado" not in st.session_state:
        st.session_state.autenticado = False
        st.session_state.usuario_actual = ""

    if not st.session_state.autenticado:
        col_logo, col_title = st.columns([1, 4])
        with col_logo:
            if os.path.exists(LOGO_PATH):
                st.image(LOGO_PATH, width=140)
        with col_title:
            st.title("🦅 Condor Café — Acceso Restringido")
            st.markdown("Sistema de Inteligencia Comercial y Pricing | **CIR Agro — Café Roldán**")
        
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            with st.form("login_form"):
                usuario = st.text_input("Usuario").strip().lower()
                clave = st.text_input("Contraseña", type="password")
                submit = st.form_submit_button("Ingresar al Simulador")
                
                if submit:
                    usuarios_validos = st.secrets.get("usuarios", {
                        "samuel": "Condor2026*",
                        "paula": "Roldan2026*",
                        "isabela": "Citara2026*"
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
@st.cache_data(ttl=1800)
def obtener_datos_mercado():
    trm_val = 4150.0
    fuente_trm = "Respaldo Manual"
    try:
        resp = requests.get("https://www.datos.gov.co/resource/32sa-8pi3.json?$limit=1&$order=vigenciahasta DESC", timeout=5)
        if resp.status_code == 200 and len(resp.json()) > 0:
            trm_val = float(resp.json()[0]["valor"])
            fuente_trm = "Banco de la República (En vivo)"
    except Exception:
        pass

    contrato_c_val = 2.60
    fuente_ice = "Respaldo Manual"
    try:
        ticker = yf.Ticker("KC=F")
        hist = ticker.history(period="1d")
        if not hist.empty:
            contrato_c_val = round(float(hist["Close"].iloc[-1]) / 100.0, 4)
            fuente_ice = "ICE NYSE (En vivo)"
    except Exception:
        pass

    return trm_val, fuente_trm, contrato_c_val, fuente_ice

trm_auto, fuente_trm, contrato_c_auto, fuente_ice = obtener_datos_mercado()

# --- ENCABEZADO CON LOGO ---
col_h1, col_h2, col_h3 = st.columns([1, 4, 1])
with col_h1:
    if os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, width=120)
with col_h2:
    st.title("🦅 Condor Café — Simulador Comercial V3.0")
    st.caption(f"Ejecutivo activo: **{st.session_state.usuario_actual}** | Centro de Innovación Roldán — Café Roldán")
with col_h3:
    st.write("")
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
precio_cooperandes = st.sidebar.number_input("Referencia Cooperandes Factor 94 (COP/carga)", value=2450000.0, step=10000.0, format="%.0f", help="Solo referencia visual. No se usa en los cálculos.")
precio_plaza = st.sidebar.number_input("Precio Comercial en Plaza (COP/carga)", value=2450000.0, step=10000.0, format="%.0f")
prima_caficultor_cop = st.sidebar.number_input("Prima al Caficultor (COP/carga 125 kg)", value=150000.0, step=10000.0, format="%.0f")

st.sidebar.subheader("3. Logística y Costos Financieros")
cle = st.sidebar.number_input("Costos Logísticos Exportación - CLE (USD/lb)", value=0.25, step=0.01, format="%.4f")
volumen_kg = st.sidebar.number_input("Volumen Negociado (kg café verde)", value=5000.0, step=100.0, format="%.1f")
tasa_interes = st.sidebar.number_input("Tasa Interés Mensual (%)", value=2.0, step=0.1, format="%.2f") / 100.0
meses_fin = st.sidebar.number_input("Meses de Financiación", value=1.0, step=0.5, format="%.1f")

# --- DICCIONARIO DE TRADUCCIONES PARA EL PDF ---
TEXTOS_PDF = {
    "Español": {
        "subtitulo": "Oferta Comercial de Cafe Verde de Especialidad",
        "fecha": "Fecha de Emision",
        "vigencia": "Vigencia de la Oferta",
        "cliente": "Empresa Cliente",
        "lote": "Codigo del Lote",
        "origen": "Origen",
        "proceso": "Proceso",
        "variedad": "Variedad",
        "norma": "Norma de Exportacion",
        "factor": "Factor de Rendimiento",
        "humedad": "Humedad (HR)",
        "volumen": "Volumen Ofertado",
        "precio_unit": "Precio Ofertado",
        "valor_total": "Valor Total de la Oferta",
        "nota": "Nota: Esta cotizacion corresponde exclusivamente a las especificaciones fisicas y sensoriales descritas para el lote indicado. Sujeta a confirmacion de disponibilidad al momento del cierre.",
        "firma": "Atentamente",
        "proc_lav": "Cafe Lavado",
        "proc_nat": "Cafe Natural / Honey"
    },
    "Inglés": {
        "subtitulo": "Specialty Green Coffee Commercial Offer",
        "fecha": "Issue Date",
        "vigencia": "Offer Validity",
        "cliente": "Client Company",
        "lote": "Lot Code",
        "origen": "Origin",
        "proceso": "Process",
        "variedad": "Variety",
        "norma": "Export Grade / Standard",
        "factor": "Yield Factor",
        "humedad": "Moisture Content",
        "volumen": "Offered Volume",
        "precio_unit": "Offered Price",
        "valor_total": "Total Offer Value",
        "nota": "Note: This quotation applies exclusively to the physical and sensory specifications described for the indicated lot. Subject to availability confirmation at closing.",
        "firma": "Sincerely",
        "proc_lav": "Washed Coffee",
        "proc_nat": "Natural / Honey Coffee"
    },
    "Francés": {
        "subtitulo": "Offre Commerciale de Cafe Vert de Specialite",
        "fecha": "Date d'Emission",
        "vigencia": "Validite de l'Offre",
        "cliente": "Entreprise Cliente",
        "lote": "Code du Lot",
        "origen": "Origine",
        "proceso": "Procede",
        "variedad": "Variete",
        "norma": "Norme d'Exportation",
        "factor": "Facteur de Rendement",
        "humedad": "Humidite",
        "volumen": "Volume Offert",
        "precio_unit": "Prix Offert",
        "valor_total": "Valeur Totale de l'Offre",
        "nota": "Note : Cette cotation correspond exclusivement aux specifications physiques et sensorielles decrites pour le lot indique. Sous reserve de confirmation de disponibilite.",
        "firma": "Cordialement",
        "proc_lav": "Cafe Lave",
        "proc_nat": "Cafe Nature / Honey"
    },
    "Portugués": {
        "subtitulo": "Oferta Comercial de Cafe Verde Especial",
        "fecha": "Data de Emissao",
        "vigencia": "Validade da Oferta",
        "cliente": "Empresa Cliente",
        "lote": "Codigo do Lote",
        "origen": "Origem",
        "proceso": "Processo",
        "variedad": "Variedade",
        "norma": "Padrao de Exportacao",
        "factor": "Fator de Rendimento",
        "humedad": "Umidade",
        "volumen": "Volume Ofertado",
        "precio_unit": "Preco Ofertado",
        "valor_total": "Valor Total da Oferta",
        "nota": "Nota: Esta cotacao refere-se exclusivamente as especificacoes fisicas e sensoriais descritas para o lote indicado. Sujeita a confirmacao de disponibilidade no fechamento.",
        "firma": "Atenciosamente",
        "proc_lav": "Cafe Lavado",
        "proc_nat": "Cafe Natural / Honey"
    }
}

# --- FUNCIÓN GENERADORA DE SIMULADOR POR PROCESO ---
def renderizar_simulador(nombre_proceso, clave_proc_pdf, factor_defecto, key_prefix):
    st.subheader(f"Simulador: {nombre_proceso}")
    
    # Fila 1: Parámetros del lote (incluyendo Norma al lado de Humedad)
    c1, c2, c3, c4, c5 = st.columns([1, 1, 1.3, 1.1, 1.2])
    with c1:
        factor = st.number_input("Factor Rendimiento (kg)", value=float(factor_defecto), step=1.0, key=f"{key_prefix}_fr")
    with c2:
        humedad = st.number_input("Humedad (%)", value=10.8, step=0.1, format="%.1f", key=f"{key_prefix}_hr")
    with c3:
        norma = st.text_input("Norma", value="Excelso EP 10%", key=f"{key_prefix}_norma")
    with c4:
        rent_esc2_pct = st.number_input("Utilidad Escenario 2 (%)", value=20.0, step=1.0, format="%.1f", key=f"{key_prefix}_rent") / 100.0
    with c5:
        lb_por_saco = 70.0 * 2.20462 # 154.3234 lb
        prima_caf_usd_lb = ((prima_caficultor_cop / 125.0) * factor) / (trm * lb_por_saco)
        prima_caf_usc_lb = prima_caf_usd_lb * 100.0
        st.metric("Prima al Caficultor", f"{prima_caf_usc_lb:.2f} USc/lb", f"${prima_caficultor_cop:,.0f} COP/carga")

    # Cálculos estructurales
    lb_por_kg = 2.20462
    lb_por_saco = 70.0 * lb_por_kg # 154.3234
    volumen_lb = volumen_kg * lb_por_kg

    # Paridad Bolsa (NYSE + Prima Colombia)
    paridad_bolsa_usd = contrato_c + prima_colombia_nyse
    paridad_bolsa_cop = paridad_bolsa_usd * trm

    # Referencia Cooperandes (Solo informativa, fuera de motores)
    costo_ref_coop_usd = ((precio_cooperandes / 125.0) * factor) / (trm * lb_por_saco)
    costo_ref_coop_cop = costo_ref_coop_usd * trm

    # Costo Base Café Verde Real (Plaza + Prima Caficultor)
    costo_carga_real = precio_plaza + prima_caficultor_cop
    costo_base_real_usd = ((costo_carga_real / 125.0) * factor) / (trm * lb_por_saco)
    costo_base_real_cop = costo_base_real_usd * trm

    # Diferencia Bolsa vs Costo Base Carga Real
    dif_bolsa_vs_real_usd = paridad_bolsa_usd - costo_base_real_usd
    dif_bolsa_vs_real_cop = dif_bolsa_vs_real_usd * trm

    # Escenario 1 (Automático: SIN rentabilidad ni costo financiero -> Paridad Bolsa + CLE)
    precio_esc1_usd_lb = paridad_bolsa_usd + cle
    precio_esc1_cop_lb = precio_esc1_usd_lb * trm
    total_esc1_usd = precio_esc1_usd_lb * volumen_lb
    total_esc1_cop = total_esc1_usd * trm

    # Costos Financieros (sobre costo base real del café verde para Escenario 2)
    costo_fin_usd_lb = costo_base_real_usd * tasa_interes * meses_fin
    costo_fin_cop_lb = costo_fin_usd_lb * trm
    costo_fin_total_usd = costo_fin_usd_lb * volumen_lb
    costo_fin_total_cop = costo_fin_total_usd * trm

    # Escenario 2 (Editable: Costo Base Real + CLE con % Utilidad + Costo Financiero al final)
    utilidad_esc2_usd_lb = (costo_base_real_usd + cle) * rent_esc2_pct
    utilidad_esc2_cop_lb = utilidad_esc2_usd_lb * trm
    utilidad_esc2_usc_lb = utilidad_esc2_usd_lb * 100.0

    precio_esc2_usd_lb = ((costo_base_real_usd + cle) * (1.0 + rent_esc2_pct)) + costo_fin_usd_lb
    precio_esc2_cop_lb = precio_esc2_usd_lb * trm
    total_esc2_usd = precio_esc2_usd_lb * volumen_lb
    total_esc2_cop = total_esc2_usd * trm

    # Diferencia entre Escenario 2 y Escenario 1
    dif_escenarios_usd_lb = precio_esc2_usd_lb - precio_esc1_usd_lb
    dif_escenarios_cop_lb = dif_escenarios_usd_lb * trm
    dif_escenarios_total_usd = total_esc2_usd - total_esc1_usd
    dif_escenarios_total_cop = total_esc2_cop - total_esc1_cop

    st.markdown("---")
    # Indicador de Referencia Cooperandes (Fuera de motores de cálculo)
    st.caption(f"ℹ️ **Referencia Cooperandes (Factor 94 - Solo Informativo):** `${precio_cooperandes:,.0f} COP/carga` → Equivalente con factor {factor:.0f}: `${costo_ref_coop_usd:.4f} USD/lb` (`${costo_ref_coop_cop:,.0f} COP/lb`) — *No incluido en motores de cálculo.*")

    # Despliegue de Indicadores Clave en USD y COP
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Costo Base Verde (Plaza + Prima)", 
        f"${costo_base_real_usd:.4f} USD/lb", 
        f"${costo_base_real_cop:,.0f} COP/lb"
    )
    m2.metric(
        "Paridad Bolsa (NYSE + Prima Col)", 
        f"${paridad_bolsa_usd:.4f} USD/lb", 
        f"Dif vs Carga: ${dif_bolsa_vs_real_usd:+.4f} USD (${dif_bolsa_vs_real_cop:+,.0f} COP)"
    )
    m3.metric(
        "Costo Financiero Lote (Esc. 2)", 
        f"${costo_fin_usd_lb:.4f} USD/lb (${costo_fin_cop_lb:,.0f} COP)", 
        f"Total: ${costo_fin_total_usd:,.2f} USD (${costo_fin_total_cop:,.0f} COP)"
    )
    m4.metric(
        "Diferencia Escenario 2 vs 1", 
        f"${dif_escenarios_usd_lb:+.4f} USD/lb (${dif_escenarios_cop_lb:+,.0f} COP)", 
        f"Total: ${dif_escenarios_total_usd:+,.2f} USD (${dif_escenarios_total_cop:+,.0f} COP)"
    )

    # Comparativa Lado a Lado de Escenarios (en USD y COP)
    col_esc1, col_esc2 = st.columns(2)
    with col_esc1:
        st.info(f"""
        **📌 ESCENARIO 1: AUTOMÁTICO (Referencia Pura Bolsa + CLE)**
        * *Sin rentabilidad ni costo financiero aplicados*
        * **Base:** Paridad Bolsa (`${paridad_bolsa_usd:.4f}` USD) + CLE (`${cle:.4f}` USD)
        * **Precio Unitario Escenario 1:** **`${precio_esc1_usd_lb:.4f} USD/lb`** | **`${precio_esc1_cop_lb:,.0f} COP/lb`**
        * **Valor Total Lote ({volumen_kg:,.0f} kg):** **`${total_esc1_usd:,.2f} USD`** | **`${total_esc1_cop:,.0f} COP`**
        """)

    with col_esc2:
        st.success(f"""
        **🎯 ESCENARIO 2: EDITABLE (Negociación Real en Plaza)**
        * **Base:** Costo Verde Real (`${costo_base_real_usd:.4f}` USD) + CLE (`${cle:.4f}` USD)
        * **Utilidad ({rent_esc2_pct*100:.1f}%):** **{utilidad_esc2_usc_lb:.2f} USc/lb** (`${utilidad_esc2_usd_lb:.4f}` USD/lb | `${utilidad_esc2_cop_lb:,.0f}` COP/lb)
        * **Costo Financiero Sumado:** `${costo_fin_usd_lb:.4f}` USD/lb (`${costo_fin_cop_lb:,.0f}` COP/lb)
        * **Precio de Venta:** **`${precio_esc2_usd_lb:.4f} USD/lb`** | **`${precio_esc2_cop_lb:,.0f} COP/lb`**
        * **Valor Total ({volumen_kg:,.0f} kg):** **`${total_esc2_usd:,.2f} USD`** | **`${total_esc2_cop:,.0f} COP`**
        """)

    # --- SECCIÓN DE COTIZACIÓN PDF PARA EL CLIENTE Y TRAZABILIDAD ---
    st.markdown("---")
    st.subheader("📄 Generación de Oferta Comercial (PDF) y Trazabilidad")
    
    with st.expander("Configurar idioma, moneda y datos del cliente para el PDF", expanded=True):
        p_col1, p_col2, p_col3, p_col4 = st.columns(4)
        with p_col1:
            idioma_pdf = st.selectbox("Idioma del Reporte PDF", ["Español", "Inglés", "Francés", "Portugués"], key=f"{key_prefix}_idioma")
            moneda_pdf = st.selectbox("Moneda del Reporte PDF", ["USD", "COP"], key=f"{key_prefix}_moneda")
        with p_col2:
            cliente_empresa = st.text_input("Empresa del Cliente", value="Tostaduría Internacional", key=f"{key_prefix}_cli")
            codigo_lote = st.text_input("Código del Lote", value="FSE-2026-01", key=f"{key_prefix}_lote")
        with p_col3:
            variedad = st.text_input("Variedad", value="Caturra / Castillo", key=f"{key_prefix}_var")
            origen = st.text_input("Origen", value="Ciudad Bolívar, Antioquia - Colombia", key=f"{key_prefix}_ori")
        with p_col4:
            vigencia = st.text_input("Vigencia de la Oferta", value="48 horas", key=f"{key_prefix}_vig")
            valor_defecto_oferta = round(precio_esc2_usd_lb, 4) if moneda_pdf == "USD" else round(precio_esc2_cop_lb, 0)
            precio_ofertado_pdf = st.number_input(
                f"Precio Ofertado ({moneda_pdf}/lb)", 
                value=float(valor_defecto_oferta), 
                step=0.01 if moneda_pdf == "USD" else 50.0, 
                format="%.4f" if moneda_pdf == "USD" else "%.0f", 
                key=f"{key_prefix}_poferta"
            )

        e1, e2 = st.columns(2)
        with e1:
            ejecutivo_nombre = st.text_input("Ejecutivo Comercial", value=st.session_state.usuario_actual, key=f"{key_prefix}_ejec")
        with e2:
            ejecutivo_contacto = st.text_input("Contacto / Correo", value="comercial@caferoldan.com", key=f"{key_prefix}_cont")

    # Construcción del PDF Multilingüe y Moneda Seleccionable
    def crear_pdf_cliente():
        t = TEXTOS_PDF[idioma_pdf]
        pdf = FPDF()
        pdf.add_page()
        
        # Logo en encabezado si existe
        if os.path.exists(LOGO_PATH):
            pdf.image(LOGO_PATH, x=15, y=10, w=28)
            pdf.set_xy(48, 12)
        else:
            pdf.set_xy(15, 12)

        pdf.set_font("Arial", "B", 15)
        pdf.cell(0, 8, "CIR AGRO - CAFE ROLDAN | FINCA SANTA ELENA", ln=True, align="L")
        if os.path.exists(LOGO_PATH):
            pdf.set_x(48)
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 6, t["subtitulo"], ln=True, align="L")
        pdf.ln(14)

        zona = pytz.timezone("America/Bogota")
        fecha_str = datetime.now(zona).strftime("%Y-%m-%d %H:%M")

        pdf.set_font("Arial", "B", 10)
        pdf.cell(0, 7, f"{t['fecha']}: {fecha_str} (COT)   |   {t['vigencia']}: {vigencia}", ln=True)
        pdf.cell(0, 7, f"{t['cliente']}: {cliente_empresa}", ln=True)
        pdf.ln(4)

        # Formateo de precios según moneda elegida
        valor_total_ofertado = precio_ofertado_pdf * volumen_lb
        if moneda_pdf == "USD":
            str_precio_unit = f"USD ${precio_ofertado_pdf:,.4f} / lb"
            str_valor_total = f"USD ${valor_total_ofertado:,.2f}"
        else:
            str_precio_unit = f"COP ${precio_ofertado_pdf:,.0f} / lb"
            str_valor_total = f"COP ${valor_total_ofertado:,.0f}"

        datos_tabla = [
            (t["lote"], codigo_lote),
            (t["origen"], origen),
            (t["proceso"], t[clave_proc_pdf]),
            (t["variedad"], variedad),
            (t["norma"], norma),
            (t["factor"], f"{factor:.0f} kg"),
            (t["humedad"], f"{humedad:.1f} %"),
            (t["volumen"], f"{volumen_kg:,.1f} kg ({volumen_lb:,.1f} lb)"),
            (t["precio_unit"], str_precio_unit),
            (t["valor_total"], str_valor_total),
        ]

        for etiqueta, valor in datos_tabla:
            pdf.set_font("Arial", "B", 10)
            pdf.cell(72, 8.5, f" {etiqueta}:", border=1)
            pdf.set_font("Arial", "", 10)
            pdf.cell(118, 8.5, f" {valor}", border=1, ln=True)

        pdf.ln(8)
        pdf.set_font("Arial", "I", 9.5)
        pdf.multi_cell(0, 5.5, t["nota"])
        pdf.ln(6)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(0, 6, f"{t['firma']}: {ejecutivo_nombre} | {ejecutivo_contacto}", ln=True)

        return bytes(pdf.output())

    b1, b2 = st.columns(2)
    with b1:
        pdf_bytes = crear_pdf_cliente()
        st.download_button(
            label=f"📄 Descargar Oferta Comercial ({idioma_pdf} - {moneda_pdf})",
            data=pdf_bytes,
            file_name=f"Oferta_{codigo_lote}_{idioma_pdf}_{moneda_pdf}.pdf",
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
            "Norma": norma,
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
            "Costo_Base_Verde_USD_lb": round(costo_base_real_usd, 4),
            "Costo_Base_Verde_COP_lb": round(costo_base_real_cop, 0),
            "Costo_Financiero_USD_lb": round(costo_fin_usd_lb, 4),
            "Precio_Esc1_Auto_USD_lb": round(precio_esc1_usd_lb, 4),
            "Precio_Esc2_Edit_USD_lb": round(precio_esc2_usd_lb, 4),
            "Precio_Esc2_Edit_COP_lb": round(precio_esc2_cop_lb, 0),
            "Valor_Total_Esc2_USD": round(total_esc2_usd, 2),
            "Valor_Total_Esc2_COP": round(total_esc2_cop, 0),
            "Moneda_PDF": moneda_pdf,
            "Precio_Ofertado_PDF": precio_ofertado_pdf,
            "Diferencia_Bolsa_vs_Carga_USD_lb": round(dif_bolsa_vs_real_usd, 4)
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
    renderizar_simulador("Café Lavado", "proc_lav", 94.0, "lav")

with tab_naturales:
    renderizar_simulador("Café Natural / Honey", "proc_nat", 150.0, "nat")
