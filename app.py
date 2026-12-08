import streamlit as st
import pandas as pd
import requests
import yfinance as yf
from fpdf import FPDF
from datetime import datetime
import pytz
import os

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Condor Café V4.1 | CIR Agro - Café Roldán", page_icon="🦅", layout="wide")

LOGO_PATH = "logo_ciragro.png"
LB_POR_KG = 2.20462
LB_POR_SACO = 70.0 * LB_POR_KG  # 154.3234 lb
RATIO_HONEY_VS_LAV = 1.13       # FR_honey = 1.13 * FR_lav (94 -> 106.22 kg)
RATIO_NAT_VS_LAV = 150.0 / 94.0 # FR_nat = 1.595745 * FR_lav (94 -> 150.0 kg)
CONST_CCH_FR_LAV = 94.0 * 0.16  # 15.04 (% CCH -> CV = 15.04 / FR_lav -> 94 = 16.0%)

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

# --- 2. CAPTURA DE DATOS EN TIEMPO REAL (TRIPLE BLINDAJE TRM Y ICE) ---
@st.cache_data(ttl=1800, show_spinner="Consultando TRM y Contrato C en vivo...")
def obtener_datos_mercado():
    trm_val = None
    fuente_trm = "Respaldo Manual"
    vigencia_trm = ""
    headers = {"User-Agent": "Mozilla/5.0 (CondorCafe/4.1)"}

    # Intento 1: Datos Abiertos Colombia (Superfinanciera / BanRep)
    try:
        url_trm = "https://www.datos.gov.co/resource/32sa-8pi3.json?$limit=1&$order=vigenciahasta DESC"
        resp = requests.get(url_trm, headers=headers, timeout=12)
        if resp.status_code == 200 and len(resp.json()) > 0:
            dato = resp.json()[0]
            trm_val = float(dato["valor"])
            fecha_vig = dato.get("vigenciahasta", "")[:10]
            fuente_trm = f"Superfinanciera / BanRep ({fecha_vig})"
    except Exception:
        pass

    # Intento 2: Respaldo automático Yahoo Finance (USD/COP)
    if trm_val is None:
        try:
            fx = yf.Ticker("COP=X").history(period="5d")
            if not fx.empty:
                trm_val = round(float(fx["Close"].iloc[-1]), 2)
                fuente_trm = "Yahoo Finance USD/COP (En vivo)"
        except Exception:
            pass

    # Intento 3: Respaldo manual si ambas APIs caen
    if trm_val is None:
        trm_val = 3650.0
        fuente_trm = "Respaldo Manual (Verificar)"

    contrato_c_val = 2.60
    fuente_ice = "Respaldo Manual"
    try:
        ticker = yf.Ticker("KC=F")
        hist = ticker.history(period="5d")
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
    st.title("🦅 Condor Café — Simulador Comercial V4.1")
    st.caption(f"Ejecutivo activo: **{st.session_state.usuario_actual}** | Centro de Innovación Roldán — Café Roldán")
with col_h3:
    st.write("")
    if st.button("Cerrar Sesión"):
        st.session_state.autenticado = False
        st.rerun()

# --- 3. BARRA LATERAL: VECTORES PARAMÉTRICOS GLOBALES ---
st.sidebar.header("📊 Vectores Paramétricos")
if st.sidebar.button("🔄 Actualizar TRM y Bolsa ahora"):
    obtener_datos_mercado.clear()
    st.rerun()

if "Respaldo Manual" in fuente_trm or "Respaldo Manual" in fuente_ice:
    st.sidebar.warning("⚠️ Alguna fuente en vivo no respondió; verifica los valores manuales.")

st.sidebar.subheader("1. Mercado Internacional y Divisas")
contrato_c = st.sidebar.number_input(f"Contrato C Base (USD/lb) [{fuente_ice}]", value=contrato_c_auto, step=0.01, format="%.4f")
prima_colombia_nyse = st.sidebar.number_input("Prima Suaves Colombianos FNC (USD/lb)", value=0.25, step=0.01, format="%.4f")
trm = st.sidebar.number_input(f"TRM (COP/USD) [{fuente_trm}]", value=trm_auto, step=10.0, format="%.2f")

st.sidebar.subheader("2. Mercado Local (Ciudad Bolívar — Ancla)")
precio_cooperandes = st.sidebar.number_input(
    "Referencia Cooperandes Factor 94 (COP/carga)",
    value=2450000.0,
    step=10000.0,
    format="%.0f",
    help="Solo referencia visual. No se usa en los cálculos."
)
precio_plaza_cps = st.sidebar.number_input(
    "Precio Comercial en Plaza CPS (COP/carga 125 kg)",
    value=2450000.0,
    step=10000.0,
    format="%.0f",
    help="Ancla maestra base FR 94 para calcular Lavados, Honeys y Naturales."
)

st.sidebar.subheader("3. Parámetros Financieros y Volumen")
volumen_kg = st.sidebar.number_input("Volumen Negociado (kg café verde)", value=5000.0, step=100.0, format="%.1f")
tasa_interes = st.sidebar.number_input("Tasa Interés Mensual (%)", value=2.0, step=0.1, format="%.2f") / 100.0
meses_fin = st.sidebar.number_input("Meses de Financiación", value=1.0, step=0.5, format="%.1f")

# --- 4. CONVERSOR GRAVIMÉTRICO CRUZADO Y TABLERO DE 3 ESCENARIOS ---
st.markdown("---")
st.subheader("🔄 Conversor Gravimétrico y Comparativa Simultánea (Ancla CPS Plaza)")
st.caption(f"ℹ️ **TRM Activa:** `${trm:,.2f} COP/USD` ({fuente_trm}) | **Referencia Cooperandes (FR 94 - Solo Informativo):** `${precio_cooperandes:,.0f} COP/carga`")

conv_c1, conv_c2 = st.columns([2.2, 1])
with conv_c1:
    modo_entrada = st.radio(
        "Selecciona la unidad física conocida del lote:",
        [
            "Factor Lavado (kg CPS)",
            "Factor Honey (kg)",
            "Factor Natural (kg CSB)",
            "Conversión Cereza Húmeda (% CCH → CV)"
        ],
        horizontal=True
    )

with conv_c2:
    if modo_entrada == "Factor Lavado (kg CPS)":
        val_entrada = st.number_input("Digita Factor Lavado (kg)", min_value=70.0, max_value=140.0, value=94.0, step=1.0, format="%.1f")
        fr_lav_eq = val_entrada
    elif modo_entrada == "Factor Honey (kg)":
        val_entrada = st.number_input("Digita Factor Honey (kg)", min_value=80.0, max_value=160.0, value=106.2, step=0.5, format="%.1f")
        fr_lav_eq = val_entrada / RATIO_HONEY_VS_LAV
    elif modo_entrada == "Factor Natural (kg CSB)":
        val_entrada = st.number_input("Digita Factor Natural (kg)", min_value=110.0, max_value=220.0, value=150.0, step=1.0, format="%.1f")
        fr_lav_eq = val_entrada / RATIO_NAT_VS_LAV
    else:
        val_entrada = st.number_input("Digita Conversión CCH → CV (%)", min_value=10.0, max_value=22.0, value=16.0, step=0.1, format="%.2f")
        fr_lav_eq = (CONST_CCH_FR_LAV * 100.0) / val_entrada

# Despeje sincronizado de factores y paridad económica
fr_honey_eq = fr_lav_eq * RATIO_HONEY_VS_LAV
fr_nat_eq = fr_lav_eq * RATIO_NAT_VS_LAV
conv_cch_pct_eq = (CONST_CCH_FR_LAV / fr_lav_eq) * 100.0
kg_cch_por_kg_cv = 100.0 / conv_cch_pct_eq

# Precios de paridad por kg de materia prima seca (anclados a CPS plaza base FR 94)
precio_kg_cps = precio_plaza_cps / 125.0
precio_kg_honey_paridad = precio_kg_cps * (fr_lav_eq / fr_honey_eq)
precio_kg_nat_paridad = precio_kg_cps * (fr_lav_eq / fr_nat_eq)

# Costo base verde sin primas ni CLE (misma paridad gravimétrica por saco de 70 kg)
costo_base_ancla_usd_lb = (precio_kg_cps * fr_lav_eq) / (trm * LB_POR_SACO)
costo_base_ancla_cop_lb = costo_base_ancla_usd_lb * trm

df_comparativa_3 = pd.DataFrame([
    {
        "Proceso del Lote": "☕ Café Lavado (CPS)",
        "Factor Equivalente (kg / saco 70 kg)": f"{fr_lav_eq:.1f} kg",
        "Conv. CCH → CV Est.": f"{conv_cch_pct_eq:.2f}% ({kg_cch_por_kg_cv:.2f} kg cch/kg CV)",
        "Paridad Materia Prima Seca": f"${precio_kg_cps:,.0f} COP/kg CPS",
        "Costo Base Verde (Sin Primas ni CLE)": f"${costo_base_ancla_usd_lb:.4f} USD/lb (${costo_base_ancla_cop_lb:,.0f} COP/lb)"
    },
    {
        "Proceso del Lote": "🍯 Café Honey",
        "Factor Equivalente (kg / saco 70 kg)": f"{fr_honey_eq:.1f} kg",
        "Conv. CCH → CV Est.": f"{conv_cch_pct_eq:.2f}% ({kg_cch_por_kg_cv:.2f} kg cch/kg CV)",
        "Paridad Materia Prima Seca": f"${precio_kg_honey_paridad:,.0f} COP/kg Honey",
        "Costo Base Verde (Sin Primas ni CLE)": f"${costo_base_ancla_usd_lb:.4f} USD/lb (${costo_base_ancla_cop_lb:,.0f} COP/lb)"
    },
    {
        "Proceso del Lote": "🍒 Café Natural (CSB)",
        "Factor Equivalente (kg / saco 70 kg)": f"{fr_nat_eq:.1f} kg",
        "Conv. CCH → CV Est.": f"{conv_cch_pct_eq:.2f}% ({kg_cch_por_kg_cv:.2f} kg cch/kg CV)",
        "Paridad Materia Prima Seca": f"${precio_kg_nat_paridad:,.0f} COP/kg Bola",
        "Costo Base Verde (Sin Primas ni CLE)": f"${costo_base_ancla_usd_lb:.4f} USD/lb (${costo_base_ancla_cop_lb:,.0f} COP/lb)"
    }
])

st.dataframe(df_comparativa_3, use_container_width=True, hide_index=True)
st.caption("La tabla superior refleja la paridad gravimétrica pura del ancla de plaza. Ingresa abajo en cada pestaña la **Prima Diferenciada al Caficultor** y el **CLE específico del posproceso** para calcular el precio final de venta.")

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
        "proc_hon": "Cafe Honey",
        "proc_nat": "Cafe Natural"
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
        "proc_hon": "Honey Coffee",
        "proc_nat": "Natural Coffee"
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
        "proc_hon": "Cafe Honey",
        "proc_nat": "Cafe Nature"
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
        "proc_hon": "Cafe Honey",
        "proc_nat": "Cafe Natural"
    }
}

# --- 5. FUNCIÓN GENERADORA DE SIMULADOR POR PROCESO ---
def renderizar_simulador(nombre_proceso, clave_proc_pdf, factor_sincronizado, prima_defecto_cop, cle_defecto_usd, key_prefix):
    st.subheader(f"Simulador Comercial: {nombre_proceso}")

    # Fila 1: Parámetros físicos y comerciales específicos del proceso
    c1, c2, c3, c4, c5, c6 = st.columns([1, 1.25, 1.15, 0.9, 1.2, 1.0])
    with c1:
        factor_proc = st.number_input(
            "Factor Proceso (kg)",
            value=round(float(factor_sincronizado), 1),
            step=0.5,
            format="%.1f",
            key=f"{key_prefix}_fr"
        )
    with c2:
        prima_caf_cop = st.number_input(
            "Prima Caficultor (COP/carga eq.)",
            value=float(prima_defecto_cop),
            step=10000.0,
            format="%.0f",
            key=f"{key_prefix}_prima",
            help="Incentivo diferencial por carga equivalente de 125 kg."
        )
    with c3:
        cle_proc = st.number_input(
            "CLE Proceso (USD/lb)",
            value=float(cle_defecto_usd),
            step=0.01,
            format="%.4f",
            key=f"{key_prefix}_cle",
            help="Costos logísticos, trilla y exportación específicos de este posproceso."
        )
    with c4:
        humedad = st.number_input("Humedad (%)", value=10.8, step=0.1, format="%.1f", key=f"{key_prefix}_hr")
    with c5:
        norma = st.text_input("Norma", value="Excelso EP 10%", key=f"{key_prefix}_norma")
    with c6:
        rent_esc2_pct = st.number_input("Utilidad Esc. 2 (%)", value=20.0, step=1.0, format="%.1f", key=f"{key_prefix}_rent") / 100.0

    # Despeje del factor lavado equivalente si el usuario edita directamente el factor dentro de la pestaña
    if key_prefix == "lav":
        fr_lav_local = factor_proc
    elif key_prefix == "hon":
        fr_lav_local = factor_proc / RATIO_HONEY_VS_LAV
    else:
        fr_lav_local = factor_proc / RATIO_NAT_VS_LAV

    # Cálculos estructurales
    volumen_lb = volumen_kg * LB_POR_KG
    paridad_bolsa_usd = contrato_c + prima_colombia_nyse
    paridad_bolsa_cop = paridad_bolsa_usd * trm

    # Costo base de materia prima seca (anclado a CPS plaza) + Prima diferenciada del proceso
    precio_kg_mp_paridad = (precio_plaza_cps / 125.0) * (fr_lav_local / factor_proc)
    prima_kg_mp = prima_caf_cop / 125.0
    costo_kg_mp_con_prima = precio_kg_mp_paridad + prima_kg_mp

    costo_base_real_usd = (costo_kg_mp_con_prima * factor_proc) / (trm * LB_POR_SACO)
    costo_base_real_cop = costo_base_real_usd * trm

    prima_caf_usd_lb = (prima_kg_mp * factor_proc) / (trm * LB_POR_SACO)
    prima_caf_usc_lb = prima_caf_usd_lb * 100.0

    dif_bolsa_vs_real_usd = paridad_bolsa_usd - costo_base_real_usd
    dif_bolsa_vs_real_cop = dif_bolsa_vs_real_usd * trm

    # Escenario 1 (Automático: SIN rentabilidad ni costo financiero -> Paridad Bolsa + CLE Proceso)
    precio_esc1_usd_lb = paridad_bolsa_usd + cle_proc
    precio_esc1_cop_lb = precio_esc1_usd_lb * trm
    total_esc1_usd = precio_esc1_usd_lb * volumen_lb
    total_esc1_cop = total_esc1_usd * trm

    # Costos Financieros (sobre costo base real del café verde para Escenario 2)
    costo_fin_usd_lb = costo_base_real_usd * tasa_interes * meses_fin
    costo_fin_cop_lb = costo_fin_usd_lb * trm
    costo_fin_total_usd = costo_fin_usd_lb * volumen_lb
    costo_fin_total_cop = costo_fin_total_usd * trm

    # Escenario 2 (Editable: Costo Base Real + CLE Proceso con % Utilidad + Costo Financiero al final)
    utilidad_esc2_usd_lb = (costo_base_real_usd + cle_proc) * rent_esc2_pct
    utilidad_esc2_cop_lb = utilidad_esc2_usd_lb * trm
    utilidad_esc2_usc_lb = utilidad_esc2_usd_lb * 100.0

    precio_esc2_usd_lb = ((costo_base_real_usd + cle_proc) * (1.0 + rent_esc2_pct)) + costo_fin_usd_lb
    precio_esc2_cop_lb = precio_esc2_usd_lb * trm
    total_esc2_usd = precio_esc2_usd_lb * volumen_lb
    total_esc2_cop = total_esc2_usd * trm

    dif_escenarios_usd_lb = precio_esc2_usd_lb - precio_esc1_usd_lb
    dif_escenarios_cop_lb = dif_escenarios_usd_lb * trm
    dif_escenarios_total_usd = total_esc2_usd - total_esc1_usd
    dif_escenarios_total_cop = total_esc2_cop - total_esc1_cop

    st.markdown("---")
    # Despliegue de Indicadores Clave en USD y COP
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Costo Base Verde (Ancla + Prima)",
        f"${costo_base_real_usd:.4f} USD/lb",
        f"${costo_base_real_cop:,.0f} COP/lb | Prima: {prima_caf_usc_lb:.2f} USc/lb"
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
        * **Base:** Paridad Bolsa (`${paridad_bolsa_usd:.4f}` USD) + CLE {nombre_proceso} (`${cle_proc:.4f}` USD)
        * **Precio Unitario Escenario 1:** **`${precio_esc1_usd_lb:.4f} USD/lb`** | **`${precio_esc1_cop_lb:,.0f} COP/lb`**
        * **Valor Total Lote ({volumen_kg:,.0f} kg):** **`${total_esc1_usd:,.2f} USD`** | **`${total_esc1_cop:,.0f} COP`**
        """)

    with col_esc2:
        st.success(f"""
        **🎯 ESCENARIO 2: EDITABLE (Negociación Real — {nombre_proceso})**
        * **Base:** Costo Verde Real (`${costo_base_real_usd:.4f}` USD) + CLE (`${cle_proc:.4f}` USD)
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
            codigo_lote = st.text_input("Código del Lote", value=f"FSE-{key_prefix.upper()}-2026", key=f"{key_prefix}_lote")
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

    def crear_pdf_cliente():
        t = TEXTOS_PDF[idioma_pdf]
        pdf = FPDF()
        pdf.add_page()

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
            (t["factor"], f"{factor_proc:.1f} kg"),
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
            "Factor_Proceso_kg": round(factor_proc, 1),
            "Factor_Lavado_Eq_kg": round(fr_lav_local, 1),
            "Volumen_kg": volumen_kg,
            "Contrato_C_USD_lb": contrato_c,
            "Prima_Colombia_NYSE_USD_lb": prima_colombia_nyse,
            "TRM": trm,
            "Fuente_TRM": fuente_trm,
            "Ref_Cooperandes_COP": precio_cooperandes,
            "Ancla_Plaza_CPS_COP": precio_plaza_cps,
            "Prima_Caficultor_COP": prima_caf_cop,
            "Prima_Caficultor_USc_lb": round(prima_caf_usc_lb, 2),
            "CLE_Proceso_USD_lb": cle_proc,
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

# --- 6. PESTAÑAS INDEPENDIENTES DE NEGOCIACIÓN ---
st.markdown("---")
tab_lavados, tab_honeys, tab_naturales = st.tabs(["☕ Cafés Lavados", "🍯 Cafés Honeys", "🍒 Cafés Naturales"])

with tab_lavados:
    renderizar_simulador("Café Lavado", "proc_lav", fr_lav_eq, 150000.0, 0.25, "lav")

with tab_honeys:
    renderizar_simulador("Café Honey", "proc_hon", fr_honey_eq, 250000.0, 0.28, "hon")

with tab_naturales:
    renderizar_simulador("Café Natural", "proc_nat", fr_nat_eq, 300000.0, 0.30, "nat")

# --- 7. TABLA EDUCATIVA DESPLEGABLE DE EQUIVALENCIAS (FR 84 A 125) ---
st.markdown("---")
with st.expander("📚 Tabla Educativa de Equivalencias Gravimétricas (FR 84 a 125 | Lavados, Honeys y Naturales)", expanded=False):
    st.markdown(f"""
    Esta matriz muestra las equivalencias físicas para obtener **1 saco de exportación de 70 kg de café verde (154.3234 lb)** y los precios de paridad por kilogramo de materia prima seca anclados al **Precio Comercial en Plaza CPS de hoy (`${precio_plaza_cps:,.0f} COP/carga` = `${precio_kg_cps:,.0f} COP/kg`)**:
    """)
    factores_ref = list(range(84, 101)) + list(range(102, 125, 2)) + [125]
    filas_tabla = []
    for f_l in factores_ref:
        f_h = f_l * RATIO_HONEY_VS_LAV
        f_n = f_l * RATIO_NAT_VS_LAV
        cch_pct = (CONST_CCH_FR_LAV / f_l) * 100.0
        costo_verde_usd = (precio_kg_cps * f_l) / (trm * LB_POR_SACO)
        costo_verde_cop = costo_verde_usd * trm
        p_kg_h = precio_kg_cps * (f_l / f_h)
        p_kg_n = precio_kg_cps * (f_l / f_n)

        filas_tabla.append({
            "FR Lavado (kg CPS)": f"{f_l} kg",
            "FR Honey Eq. (kg)": f"{f_h:.1f} kg",
            "FR Natural Eq. (kg CSB)": f"{f_n:.1f} kg",
            "Conv. CCH → Verde": f"{cch_pct:.2f}%",
            "Paridad Honey (COP/kg)": f"${p_kg_h:,.0f}",
            "Paridad Natural (COP/kg)": f"${p_kg_n:,.0f}",
            "Costo Verde Base (USD/lb)": f"${costo_verde_usd:.4f}",
            "Costo Verde Base (COP/lb)": f"${costo_verde_cop:,.0f}"
        })
    st.dataframe(pd.DataFrame(filas_tabla), use_container_width=True, hide_index=True)
