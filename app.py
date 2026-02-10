import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# -----------------------------------------------------------------------------
# 1. CONFIGURACIÓ VISUAL I CSS (ESTÈTICA APP)
# -----------------------------------------------------------------------------
st.set_page_config(page_title="Wendigo FinScore", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600&display=swap');
    html, body, [class*="css"]  {font-family: 'Inter', sans-serif; color: #1e293b;}
    [data-testid="stSidebar"] {background-color: #f1f5f9; border-right: 1px solid #cbd5e1;}
    h1 {color: #0f172a; font-weight: 700;}
    h2, h3 {color: #334155; font-weight: 600;}
    div[data-testid="stMetric"] {
        background-color: #ffffff; border: 1px solid #e2e8f0; padding: 20px;
        border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); text-align: center;
    }
    div[data-testid="stMetricValue"] {font-size: 26px !important; font-weight: 700 !important; color: #0f172a !important;}
    div[data-testid="stMetricLabel"] {font-size: 14px !important; color: #64748b !important;}
    .stTabs [data-baseweb="tab-list"] {gap: 8px; background-color: transparent; padding-bottom: 10px;}
    .stTabs [data-baseweb="tab"] {
        height: 45px; background-color: #ffffff; border-radius: 8px; color: #64748b;
        border: 1px solid #e2e8f0; font-weight: 600; font-size: 14px;
    }
    .stTabs [aria-selected="true"] {background-color: #0f172a !important; color: #ffffff !important; border: none;}
    [data-testid="stDataFrame"] {border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;}
    .block-container {padding-top: 2.5rem; padding-bottom: 3rem; max-width: 95%;}
    hr {margin: 30px 0; border: 0; border-top: 1px solid #e2e8f0;}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 2. MOTOR DE DADES (FILTRATGE OBERTURES INTERMÈDIES)
# -----------------------------------------------------------------------------
def netejar_codi(val):
    if pd.isna(val): return ""
    return str(val).strip().split(' ')[0].replace('.', '')

def format_euro(valor):
    return f"{valor:,.0f}".replace(',', 'X').replace('.', ',').replace('X', '.') + " €"

def classificar_compte(codi):
    c = str(codi).strip()
    if c.startswith('70'): return 'Vendes' 
    if c.startswith('60'): return 'Cost Vendes'
    if c.startswith('61'): return 'Variació Existències' 
    if c.startswith('71'): return 'Variació Existències' 
    if c.startswith('62'): return 'Exteriors' 
    if c.startswith('64'): return 'Personal'
    if c.startswith('68'): return 'Amortitzacions'
    if c.startswith('66'): return 'Financers'
    if c.startswith('76'): return 'Financers'
    if c.startswith('6'): return 'Altres Despeses'
    if c.startswith('7'): return 'Altres Ingressos' 
    if c.startswith('57'): return 'Tresoreria'
    if c.startswith('43'): return 'Clients'
    if c.startswith('3'): return 'Existències'
    if c.startswith('2'): return 'Actiu No Corrent'
    if c.startswith('40') or c.startswith('41'): return 'Proveïdors'
    if c.startswith('47'): return 'Hisenda Publica'
    if c.startswith('46'): return 'Remuneracions Pendent'
    if c.startswith('52'): return 'Deute Bancari C/T'
    if c.startswith('16') or c.startswith('17'): return 'Deute Bancari LL/T'
    if c.startswith('1') or c.startswith('55'): return 'Fons Propis'
    return 'Altres'

def parse_money_robust(x):
    if pd.isna(x) or str(x).strip() == '': return 0.0
    if isinstance(x, (float, int)): return float(x)
    s = str(x).strip().replace('€', '').replace(' ', '')
    if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
    elif ',' in s: s = s.replace(',', '.')
    try: return float(s)
    except: return 0.0

def parse_dates_robust(series):
    dates = pd.to_datetime(series, errors='coerce')
    if dates.isna().sum() > (len(series) * 0.2):
        dates = pd.to_datetime(series, dayfirst=True, errors='coerce')
    return dates

def calcular_kpis_pl(df_subset):
    kpis = df_subset.groupby('Grup')['Import'].sum()
    vendes = abs(kpis.get('Vendes', 0))
    cost_vendes = kpis.get('Cost Vendes', 0) + kpis.get('Variació Existències', 0)
    marge = vendes - cost_vendes
    cost_op = kpis.get('Personal', 0) + kpis.get('Exteriors', 0) + kpis.get('Altres Despeses', 0)
    altres_ing = abs(kpis.get('Altres Ingressos', 0))
    ebitda = marge + altres_ing - cost_op
    amort = kpis.get('Amortitzacions', 0)
    financers = kpis.get('Financers', 0)
    resultat = ebitda - amort - financers
    return {"Vendes": vendes, "Marge Brut": marge, "EBITDA": ebitda, "Resultat Net": resultat}

def carregar_dades(file, any_seleccionat, mesos):
    if file is None: return None, None, None, None, None
    try:
        if file.name.endswith('.csv'):
            try:
                df = pd.read_csv(file, sep=',', encoding='utf-8', on_bad_lines='skip', dtype=str)
                if len(df.columns) < 3: raise Exception
            except:
                file.seek(0)
                df = pd.read_csv(file, sep=';', encoding='utf-8', on_bad_lines='skip', dtype=str)
        else:
            df = pd.read_excel(file, dtype=str)
            
        df.columns = df.columns.str.strip().str.lower()
        col_data = next((c for c in df.columns if 'data' in c or 'date' in c), None)
        col_codi = next((c for c in df.columns if 'compte' in c or 'account' in c or 'codi' in c), None)
        col_deure = next((c for c in df.columns if 'deure' in c or 'debe' in c), None)
        col_haver = next((c for c in df.columns if 'haver' in c or 'haber' in c), None)
        col_conc = next((c for c in df.columns if 'conc' in c or 'desc' in c), None)
        col_nom = next((c for c in df.columns if 'nom' in c or 'name' in c), col_conc)
        col_ass = next((c for c in df.columns if 'assentament' in c or 'asiento' in c), None)
        col_lin = next((c for c in df.columns if 'línia' in c or 'linea' in c), None)

        if not col_data or not col_codi:
            st.error("Error: Falten columnes Data o Compte.")
            return None, None, None, None, None

        # DEDUPLICACIÓ STRICT (Mateix assentament, línia, data i imports)
        dedup_cols = []
        if col_ass: dedup_cols.append(col_ass)
        if col_lin: dedup_cols.append(col_lin)
        if col_data: dedup_cols.append(col_data) 
        if col_deure: dedup_cols.append(col_deure)
        if dedup_cols: df.drop_duplicates(subset=dedup_cols, keep='first', inplace=True)

        df['Data'] = parse_dates_robust(df[col_data])
        df['Any'] = df['Data'].dt.year
        df['Mes'] = df['Data'].dt.strftime('%Y-%m')
        df['Codi Net'] = df[col_codi].apply(netejar_codi)
        df['Grup'] = df['Codi Net'].apply(classificar_compte)
        val_deure = df[col_deure].apply(parse_money_robust) if col_deure else 0.0
        val_haver = df[col_haver].apply(parse_money_robust) if col_haver else 0.0
        df['Import'] = val_deure - val_haver

        # --- LÒGICA CRÍTICA: ELIMINAR OBERTURES REPETITIVES ---
        any_min = df['Any'].min() # El primer any de l'arxiu (2024)
        
        mask_obertura = pd.Series([False]*len(df))
        if col_conc:
            mask_obertura = df[col_conc].str.contains('obertura|apertura|opening|inicial', case=False, na=False)
            # A vegades el tipus també ajuda
            col_tipus = next((c for c in df.columns if 'tipus' in c or 'type' in c), None)
            if col_tipus:
                mask_obertura = mask_obertura | df[col_tipus].str.contains('obertura|apertura', case=False, na=False)

        # Obertura INTERMÈDIA: És obertura PERÒ no és del primer any. Aquesta és la que duplica saldos.
        mask_obertura_duplicada = mask_obertura & (df['Any'] > any_min)

        mask_tancament = pd.Series([False]*len(df))
        if col_conc:
            mask_tancament = df[col_conc].str.contains('tancament|cierre|closing|regularitzaci', case=False, na=False)

        # DEFINICIÓ DE DATASETS
        
        # 1. Global (per a Comparador): Sense cap obertura ni tancament (només fluxos purs)
        df_global_pl = df[(~mask_obertura) & (~mask_tancament)].copy()
        
        # 2. P&L Any (Resultats): Només any seleccionat, sense obertura ni tancament
        mask_any = df['Any'] == any_seleccionat
        df_pl = df[mask_any & (~mask_obertura) & (~mask_tancament)].copy()
        
        # 3. BALANÇ (Clients/Prov): Acumulat fins a l'any seleccionat.
        #    IMPORTANT: 
        #    - Incloem Obertura de l'Any Mínim (Saldo inicial empresa).
        #    - EXCLOIEM Obertures posteriors (perquè ja tenim els moviments que la generen).
        #    - EXCLOIEM Tancaments (perquè posen a zero els comptes).
        mask_bs_any = df['Any'] <= any_seleccionat
        df_bs = df[mask_bs_any & (~mask_obertura_duplicada) & (~mask_tancament)].copy()
        
        # Agrupacions
        kpis_pl = df_pl.groupby('Grup')['Import'].sum()
        kpis_bs = df_bs.groupby('Grup')['Import'].sum()
        
        # CÀLCULS VARIABLES
        vendes = abs(kpis_pl.get('Vendes', 0))
        var_exist = kpis_pl.get('Variació Existències', 0)
        cost_vendes = kpis_pl.get('Cost Vendes', 0) + var_exist
        marge_brut = vendes - cost_vendes
        personal = kpis_pl.get('Personal', 0)
        exteriors = kpis_pl.get('Exteriors', 0)
        altres_desp = kpis_pl.get('Altres Despeses', 0)
        cost_op = personal + exteriors + altres_desp
        altres_ing = abs(kpis_pl.get('Altres Ingressos', 0))
        ebitda = marge_brut + altres_ing - cost_op
        amort = kpis_pl.get('Amortitzacions', 0)
        financers_net = kpis_pl.get('Financers', 0)
        ebit = ebitda - amort
        bai = ebit - financers_net
        resultat = bai * 0.75 if bai > 0 else bai
        
        tresoreria = kpis_bs.get('Tresoreria', 0)
        clients = kpis_bs.get('Clients', 0)
        existencies = kpis_bs.get('Existències', 0)
        proveidors = abs(kpis_bs.get('Proveïdors', 0))
        deute_ct = abs(kpis_bs.get('Deute Bancari C/T', 0))
        deute_llt = abs(kpis_bs.get('Deute Bancari LL/T', 0))
        deute_total = deute_ct + deute_llt
        deute_net = deute_total - tresoreria
        fons_propis = abs(kpis_bs.get('Fons Propis', 0))
        
        dies = mesos * 30
        dso = (clients / vendes * dies) if vendes > 0 else 0
        dpo = (proveidors / cost_vendes * dies) if cost_vendes > 0 else 0
        dio = (existencies / cost_vendes * dies) if cost_vendes > 0 else 0
        ratio_deute = deute_net / ebitda if ebitda > 0 else 0
        cobertura_int = (ebitda / financers_net) if financers_net > 0 else 0
        
        kpis = {
            "vendes": vendes, "marge": marge_brut, "ebitda": ebitda, "resultat": resultat,
            "cost_op": cost_op, "ebit": ebit, "financers": financers_net, "amort": amort,
            "clients": clients, "proveidors": proveidors, "tresoreria": tresoreria, 
            "existencies": existencies, "fons_propis": fons_propis, "deute_total": deute_total,
            "deute_net": deute_net, "dso": dso, "dpo": dpo, "dio": dio, "ratio_deute": ratio_deute,
            "cobertura_int": cobertura_int, "personal": personal, "exteriors": exteriors + altres_desp,
            "deute_ct": deute_ct, "deute_llt": deute_llt, "altres_ing": altres_ing
        }
        return df_pl, df_bs, kpis, col_nom, df_global_pl
    except Exception as e:
        st.error(f"Error processant: {e}")
        return None, None, None, None, None

# -----------------------------------------------------------------------------
# 3. INTERFÍCIE PRINCIPAL
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ⚙️ Configuració")
    file = st.file_uploader("Arxiu de Dades (CSV)", type=['csv','xlsx'])
    st.markdown("<hr>", unsafe_allow_html=True)
    any_sel = st.selectbox("Exercici Fiscal", [2024, 2025], index=0)
    mesos = st.slider("Mesos Tancats", 1, 12, 12)
    st.caption("Wendigo FinScore v23.3")

if file:
    st.markdown(f"# Wendigo FinScore <span style='font-size:20px; color:#64748b; font-weight:400'>| Panell de Control Financer</span>", unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    df_tendencia, df_balanc, kpi, col_nom, df_global = carregar_dades(file, any_sel, mesos)
    
    if kpi:
        pestanyes = st.tabs(["Resultats", "Tendències", "Clients", "Proveïdors", "Deute", "Circulant", "Alertes", "Comparador", "Simulador"])

        with pestanyes[0]:
            st.markdown(f"### Compte de Resultats {any_sel}")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Vendes", format_euro(kpi['vendes']))
            c2.metric("EBITDA", format_euro(kpi['ebitda']), f"{(kpi['ebitda']/kpi['vendes']*100):.1f}%")
            c3.metric("EBIT", format_euro(kpi['ebit']), f"{(kpi['ebit']/kpi['vendes']*100):.1f}%")
            c4.metric("Resultat Net", format_euro(kpi['resultat']), f"{(kpi['resultat']/kpi['vendes']*100):.1f}%")
            st.markdown("<hr>", unsafe_allow_html=True)
            c_rat, c_chart = st.columns([1, 2], gap="large")
            with c_rat:
                st.markdown("##### 📌 Ràtios de Rendibilitat")
                st.dataframe(pd.DataFrame({
                    "Indicador": ["EBITDA / Vendes", "EBIT / Vendes", "Net / Vendes", "Costos Op. / Vendes"],
                    "Valor": [
                        f"{(kpi['ebitda']/kpi['vendes']*100):.1f}%", f"{(kpi['ebit']/kpi['vendes']*100):.1f}%",
                        f"{(kpi['resultat']/kpi['vendes']*100):.1f}%", f"{(kpi['cost_op']/kpi['vendes']*100):.1f}%"
                    ]
                }), hide_index=True, use_container_width=True)
            with c_chart:
                st.markdown("##### 🌊 Estructura de Resultats")
                waterfall_data = pd.DataFrame({
                    "Concepte": ["(+) Vendes", "(-) Cost Vendes", "(=) Marge Brut", "(-) Personal", "(-) Estructura", "(=) EBITDA", "(-) Amort.", "(=) EBIT", "(-) Financ.", "(=) BAI"],
                    "Import": [
                        kpi['vendes'], -kpi['vendes'] + kpi['marge'], kpi['marge'], 
                        -kpi['personal'], -(kpi['exteriors']), kpi['ebitda'], 
                        -kpi['amort'], kpi['ebit'], -kpi['financers'], kpi['ebit'] - kpi['financers']
                    ]
                })
                st.bar_chart(waterfall_data.set_index("Concepte"))

        with pestanyes[1]:
            st.markdown(f"### Evolució Mensual {any_sel}")
            df_g = df_tendencia[df_tendencia['Grup'] == 'Vendes'].groupby('Mes')['Import'].sum().abs().reset_index()
            if not df_g.empty:
                fig = px.bar(df_g, x='Mes', y='Import', text_auto='.2s', title="Vendes Mensuals")
                fig.update_traces(marker_color='#334155', opacity=0.8)
                fig.add_scatter(x=df_g['Mes'], y=df_g['Import'], mode='lines+markers', name='Tendència', line=dict(color='#f59e0b', width=3), marker=dict(size=8, color='#f59e0b'))
                fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig, use_container_width=True)
            else: st.warning("Sense dades.")

        with pestanyes[2]:
            st.markdown("### Anàlisi de Clients")
            k1, k2, k3 = st.columns(3)
            k1.metric("Saldo Pendent", format_euro(kpi['clients']))
            k2.metric("DSO (Cobrament)", f"{kpi['dso']:.0f} dies")
            rot = (365/kpi['dso']) if kpi['dso']>0 else 0
            k3.metric("Rotació", f"{rot:.1f}x")
            st.markdown("<hr>", unsafe_allow_html=True)
            st.markdown("##### Top 20 Clients (Deute)")
            df_cl = df_balanc[df_balanc['Codi Net'].str.startswith('430')].groupby(col_nom)['Import'].sum().reset_index()
            df_cl = df_cl.sort_values('Import', ascending=False).head(20)
            st.dataframe(df_cl, use_container_width=True)

        with pestanyes[3]:
            st.markdown("### Anàlisi de Proveïdors")
            p1, p2, p3 = st.columns(3)
            p1.metric("Saldo Pendent", format_euro(kpi['proveidors']))
            p2.metric("DPO (Pagament)", f"{kpi['dpo']:.0f} dies")
            gap = kpi['dso'] - kpi['dpo']
            p3.metric("Gap Financer", f"{gap:.0f} dies", delta_color="inverse" if gap > 0 else "normal")
            st.markdown("<hr>", unsafe_allow_html=True)
            st.markdown("##### Top 20 Proveïdors")
            df_pv = df_balanc[(df_balanc['Codi Net'].str.startswith('400')) | (df_balanc['Codi Net'].str.startswith('410'))].groupby(col_nom)['Import'].sum().abs().reset_index()
            df_pv = df_pv.sort_values('Import', ascending=False).head(20)
            st.dataframe(df_pv, use_container_width=True)

        with pestanyes[4]:
            st.markdown("### Posició Financera")
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("Deute Total", format_euro(kpi['deute_total']))
            d2.metric("Deute Net", format_euro(kpi['deute_net']))
            d3.metric("Deute/EBITDA", f"{kpi['ratio_deute']:.2f}x")
            d4.metric("Cobertura Int.", f"{kpi['cobertura_int']:.1f}x")
            st.markdown("<hr>", unsafe_allow_html=True)
            g1, g2 = st.columns(2)
            with g1:
                st.markdown("##### Composició del Deute")
                st.bar_chart(pd.DataFrame({"Termini":["Curt (C/T)", "Llarg (LL/T)"], "Import":[kpi['deute_ct'], kpi['deute_llt']]}).set_index("Termini"))
            with g2:
                tp = kpi['deute_total'] + kpi['proveidors'] + kpi['fons_propis']
                aut = (kpi['fons_propis'] / tp * 100) if tp > 0 else 0
                st.metric("Autonomia Financera", f"{aut:.1f}%")
                st.progress(min(int(aut), 100))

        with pestanyes[5]:
            st.markdown("### Gestió del Circulant")
            w1, w2, w3 = st.columns(3)
            act_corr = kpi['clients'] + kpi['existencies'] + kpi['tresoreria']
            pas_corr = kpi['proveidors'] + kpi['deute_ct']
            fm = act_corr - pas_corr
            nof = kpi['clients'] + kpi['existencies'] - kpi['proveidors']
            w1.metric("Fons Maniobra", format_euro(fm))
            w2.metric("NOF", format_euro(nof))
            w3.metric("Excedent/Dèficit", format_euro(fm - nof))
            st.markdown("<hr>", unsafe_allow_html=True)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("(+) Clients DSO", f"{kpi['dso']:.0f}")
            c2.metric("(+) Estoc DIO", f"{kpi['dio']:.0f}")
            c3.metric("(-) Proveïdors DPO", f"{kpi['dpo']:.0f}")
            cc = kpi['dso'] + kpi['dio'] - kpi['dpo']
            c4.metric("(=) Cicle de Caixa", f"{cc:.0f} dies", delta_color="inverse")

        with pestanyes[6]:
            st.markdown("### Panell de Riscos")
            alerts = 0
            if kpi['tresoreria'] < (kpi['cost_op']/12): st.error(f"Tresoreria Baixa: {format_euro(kpi['tresoreria'])}"); alerts+=1
            else: st.success("Tresoreria: Correcta")
            if kpi['ratio_deute'] > 4: st.error(f"Deute Alt: {kpi['ratio_deute']:.1f}x EBITDA"); alerts+=1
            else: st.success("Deute: Sostenible")
            if kpi['resultat'] < 0: st.error("Resultat Negatiu"); alerts+=1
            if alerts == 0: st.info("Tot en ordre. Cap risc crític detectat.")

        with pestanyes[7]:
            st.markdown("### ⚔️ Comparador Avançat")
            mode_comp = st.radio("Mode", ["Anual", "Interanual (Mes)", "Lliure"], horizontal=True)
            st.markdown("<br>", unsafe_allow_html=True)
            anys_disponibles = sorted(df_global['Any'].dropna().unique().astype(int))
            nom_mesos = {"01":"Gen", "02":"Feb", "03":"Mar", "04":"Abr", "05":"Mai", "06":"Jun", "07":"Jul", "08":"Ago", "09":"Set", "10":"Oct", "11":"Nov", "12":"Des"}
            
            df_to_comp = pd.DataFrame()
            if mode_comp == "Anual":
                anys_sel = st.multiselect("Anys", anys_disponibles, default=anys_disponibles)
                if anys_sel:
                    cols = st.columns(len(anys_sel))
                    graf_data = []
                    for i, any_ in enumerate(anys_sel):
                        res = calcular_kpis_pl(df_global[df_global['Any'] == any_])
                        with cols[i]:
                            st.markdown(f"<div style='text-align:center; font-weight:bold'>{any_}</div>", unsafe_allow_html=True)
                            st.metric("Vendes", format_euro(res['Vendes']))
                            st.metric("EBITDA", format_euro(res['EBITDA']))
                        graf_data.append({"Label": str(any_), "Vendes": res['Vendes'], "EBITDA": res['EBITDA']})
                    df_to_comp = pd.DataFrame(graf_data)
            elif mode_comp == "Interanual (Mes)":
                c_mes, c_any = st.columns(2)
                mes_sel = c_mes.selectbox("Mes", list(nom_mesos.keys()), format_func=lambda x: nom_mesos[x])
                anys_sel = c_any.multiselect("Anys", anys_disponibles, default=anys_disponibles)
                if mes_sel and anys_sel:
                    cols = st.columns(len(anys_sel))
                    graf_data = []
                    for i, any_ in enumerate(anys_sel):
                        res = calcular_kpis_pl(df_global[(df_global['Any'] == any_) & (df_global['Data'].dt.strftime('%m') == mes_sel)])
                        with cols[i]:
                            st.markdown(f"<div style='text-align:center; font-weight:bold'>{nom_mesos[mes_sel]} {any_}</div>", unsafe_allow_html=True)
                            st.metric("Vendes", format_euro(res['Vendes']))
                        graf_data.append({"Label": str(any_), "Vendes": res['Vendes'], "EBITDA": res['EBITDA']})
                    df_to_comp = pd.DataFrame(graf_data)
            elif mode_comp == "Lliure":
                c_any_b, _ = st.columns(2)
                any_base = c_any_b.selectbox("Any Base", anys_disponibles)
                mesos_sel = st.multiselect("Mesos", list(nom_mesos.keys()), format_func=lambda x: nom_mesos[x], default=["01", "02"])
                if mesos_sel:
                    cols = st.columns(len(mesos_sel))
                    graf_data = []
                    for i, m in enumerate(mesos_sel):
                        res = calcular_kpis_pl(df_global[(df_global['Any'] == any_base) & (df_global['Data'].dt.strftime('%m') == m)])
                        with cols[i]:
                            st.markdown(f"<div style='text-align:center; font-weight:bold'>{nom_mesos[m]}</div>", unsafe_allow_html=True)
                            st.metric("Vendes", format_euro(res['Vendes']))
                        graf_data.append({"Label": nom_mesos[m], "Vendes": res['Vendes'], "EBITDA": res['EBITDA']})
                    df_to_comp = pd.DataFrame(graf_data)
            if not df_to_comp.empty:
                st.markdown("<hr>", unsafe_allow_html=True)
                fig = px.bar(df_to_comp, x="Label", y=["Vendes", "EBITDA"], barmode="group", text_auto='.2s')
                fig.update_traces(textposition='outside')
                fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig, use_container_width=True)

        with pestanyes[8]:
            st.markdown("### Simulador d'Escenaris")
            s1, s2, s3 = st.columns(3)
            with s1: 
                var_vendes = st.slider("Volum Vendes (%)", -30, 30, 0)
                var_preu = st.slider("Marge/Preu (%)", -10, 10, 0)
            with s2:
                var_pers = st.slider("Cost Personal (%)", -20, 20, 0)
                var_fixos = st.slider("Despeses Fixes (%)", -20, 20, 0)
            with s3:
                var_cobro = st.slider("Dies Cobrament", -30, 30, 0)
                var_pago = st.slider("Dies Pagament", -30, 30, 0)
            vendes_s = kpi['vendes'] * (1 + var_vendes/100)
            marge_base_pct = (kpi['marge'] / kpi['vendes']) if kpi['vendes'] else 0
            marge_s = vendes_s * (marge_base_pct + var_preu/100)
            pers_s = kpi['personal'] * (1 + var_pers/100)
            ext_s = kpi['exteriors'] * (1 + var_fixos/100)
            ebitda_s = marge_s - pers_s - ext_s
            res_s = (ebitda_s - kpi['amort'] - kpi['financers']) * 0.75
            dif_ebitda = ebitda_s - kpi['ebitda']
            dso_s = kpi['dso'] + var_cobro
            clients_s = (vendes_s / (mesos*30)) * dso_s
            dif_clients = clients_s - kpi['clients']
            dpo_s = kpi['dpo'] + var_pago
            prov_s = ((vendes_s - marge_s) / (mesos*30)) * dpo_s
            dif_prov = prov_s - kpi['proveidors']
            caixa_s = kpi['tresoreria'] + dif_ebitda - dif_clients + dif_prov
            st.markdown("<hr>", unsafe_allow_html=True)
            r1, r2, r3 = st.columns(3)
            r1.metric("EBITDA Estimat", format_euro(ebitda_s), f"{(ebitda_s - kpi['ebitda']):+,.0f} €")
            r2.metric("Resultat Net Estimat", format_euro(res_s), f"{(res_s - kpi['resultat']):+,.0f} €")
            r3.metric("Caixa Final Estimada", format_euro(caixa_s), f"{(caixa_s - kpi['tresoreria']):+,.0f} €", delta_color="normal" if caixa_s > kpi['tresoreria'] else "inverse")

else:
    st.markdown("""
        <div style="text-align: center; padding: 50px; background-color: #f8fafc; border-radius: 10px; border: 1px dashed #cbd5e1;">
            <h3 style="color: #64748b;">👋 Benvingut a Wendigo FinScore</h3>
            <p style="color: #94a3b8;">Per començar, carrega l'arxiu del Llibre Diari a la barra lateral.</p>
        </div>
    """, unsafe_allow_html=True)