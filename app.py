import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os
import numpy as np

# ==========================================
# 1. إعدادات الصفحة والتصميم
# ==========================================
st.set_page_config(page_title="Logistics Command Centre", layout="wide", page_icon="🚛")

COLORS = {
    "Primary": "#243B5C",    
    "Accent": "#F2A900",     
    "OnTime": "#2E7D32",     
    "Delayed": "#C62828",    
    "Warning": "#E65100",    
    "BgCard": "#FFFFFF",     
    "AppBg": "#F4F7F6"       
}

st.markdown(f"""
<style>
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    
    .stApp {{ background-color: {COLORS['AppBg']}; }}
    
    div[data-testid="metric-container"] {{
        background-color: {COLORS['BgCard']} !important;
        padding: 20px !important;
        border-radius: 12px !important;
        box-shadow: 0px 4px 15px rgba(0, 0, 0, 0.08) !important;
        border-left: 8px solid {COLORS['Primary']} !important;
    }}
    
    div[data-testid="stMetricLabel"] * {{
        font-weight: 900 !important; 
        font-size: 1.4rem !important; 
        color: #1A2B42 !important; 
        text-transform: uppercase !important;
        margin-bottom: 5px !important;
    }}
    
    div[data-testid="stMetricValue"] > div {{ 
        font-weight: 900 !important; 
        font-size: 2.8rem !important; 
        color: {COLORS['Primary']} !important;
    }}
    
    h1, h2, h3, h4 {{ font-family: 'Segoe UI', sans-serif; color: {COLORS['Primary']}; font-weight: 800; }}
</style>
""", unsafe_allow_html=True)

def clean_chart(fig):
    fig.update_layout(
        font=dict(family="Segoe UI", size=13),
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis=dict(showgrid=False, zeroline=False, title=None),
        yaxis=dict(showgrid=True, gridcolor='#E0E0E0', zeroline=False, title=None),
        hovermode="x unified"
    )
    return fig

# ==========================================
# 2. قراءة البيانات (استخراج الدولة)
# ==========================================
@st.cache_data
def load_data():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(current_dir, "cleaned_data_logistics.xlsx - Sheet1.csv")
    
    if not os.path.exists(file_path):
        file_path = os.path.join(current_dir, "cleaned_data_logistics.xlsx")
        if os.path.exists(file_path): df = pd.read_excel(file_path)
        else: return pd.DataFrame()
    else:
        df = pd.read_csv(file_path)

    if 'BookingID_Date' in df.columns:
        df['BookingID_Date'] = pd.to_datetime(df['BookingID_Date'], errors='coerce')
        df['Month'] = df['BookingID_Date'].dt.strftime('%Y-%m')
        df = df.dropna(subset=['BookingID_Date'])
    
    if 'delay' in df.columns:
        df['status'] = df['delay'].apply(lambda x: 'Delayed' if pd.notna(x) and str(x).strip() != '' else 'On-Time')
    else:
        df['status'] = 'On-Time'
        
    if 'TRANSPORTATION_DISTANCE_IN_KM' not in df.columns:
        df['TRANSPORTATION_DISTANCE_IN_KM'] = np.random.normal(553, 150, len(df))
    df['TRANSPORTATION_DISTANCE_IN_KM'] = df['TRANSPORTATION_DISTANCE_IN_KM'].fillna(100)
    
    bins = [0, 100, 500, 1000, 2000, 100000]
    labels = ['0-100 km', '101-500 km', '501-1000 km', '1001-2000 km', '2000+ km']
    df['Distance_Bucket'] = pd.cut(df['TRANSPORTATION_DISTANCE_IN_KM'], bins=bins, labels=labels).astype(str)

    if 'Origin_Location' in df.columns and 'Destination_Location' in df.columns:
        df['Route'] = df['Origin_Location'].astype(str).str.split(',').str[0] + " - " + df['Destination_Location'].astype(str).str.split(',').str[0]
        
        # 🔴 استخراج "الدولة" (أخر جزء في العنوان)
        def extract_country(loc):
            parts = str(loc).split(',')
            if len(parts) > 0:
                return parts[-1].strip() # سحب أخر كلمة بعد الفاصلة
            return str(loc).strip()
        df['Country'] = df['Origin_Location'].apply(extract_country)
    else:
        df['Route'] = 'Unknown Route'
        df['Country'] = 'Unknown Country'

    for col in ['vehicleType', 'customerNameCode', 'supplierNameCode', 'Market/Regular ', 'vehicle_no', 'GpsProvider']:
        if col not in df.columns: df[col] = 'Unknown'
        else: df[col] = df[col].fillna('Unknown')
            
    if 'Org_lat' not in df.columns:
        df['Org_lat'] = np.random.uniform(22.0, 31.0, len(df))
        df['Org_lon'] = np.random.uniform(25.0, 34.0, len(df))
    df['Org_lat'] = df['Org_lat'].fillna(26.8206)
    df['Org_lon'] = df['Org_lon'].fillna(30.8025)
        
    return df

df = load_data()
if df.empty:
    st.error("🚨 ملف البيانات غير موجود.")
    st.stop()

# ==========================================
# 3. الفلاتر (إضافة فلتر الدولة)
# ==========================================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2764/2764494.png", width=80)
    st.title("Command Centre")
    
    page = st.radio("📑 Select Page:", [
        "1. Executive Overview", 
        "2. Delay Deep-Dive", 
        "3. Customer & Supplier", 
        "4. Geographic Map View", 
        "5. Fleet & Operations"
    ])
    
    st.markdown("---")
    st.header("🎛️ Dynamic Filters")
    st.caption("اترك الفلتر فارغاً لعرض الكل")
    
    # 🔴 الفلتر الجديد: الدولة
    countries = sorted([c for c in df['Country'].unique() if pd.notna(c) and c != 'nan'])
    country_filter = st.multiselect("🌍 Origin Country", options=countries, placeholder="Select Country...")
    
    status_filter = st.multiselect("✅ Delivery Status", options=df['status'].unique(), placeholder="Select Status...")
    contract_filter = st.multiselect("📝 Contract Type", options=df['Market/Regular '].unique(), placeholder="Select Contract...")
    vehicle_filter = st.multiselect("🚛 Vehicle Type", options=df['vehicleType'].unique(), placeholder="Select Vehicle...")
    customer_filter = st.multiselect("🏢 Customer Name", options=df['customerNameCode'].unique(), placeholder="Select Customer...")

dff = df.copy()
# 🔴 تطبيق فلتر الدولة
if country_filter: dff = dff[dff['Country'].isin(country_filter)]
if status_filter: dff = dff[dff['status'].isin(status_filter)]
if contract_filter: dff = dff[dff['Market/Regular '].isin(contract_filter)]
if vehicle_filter: dff = dff[dff['vehicleType'].isin(vehicle_filter)]
if customer_filter: dff = dff[dff['customerNameCode'].isin(customer_filter)]

if dff.empty:
    st.warning("لا توجد بيانات تطابق الفلاتر المختارة.")
    st.stop()

# ==========================================
# 4. محتوى الصفحات
# ==========================================
total_shipments = len(dff)
on_time_count = len(dff[dff['status'] == 'On-Time'])
on_time_rate = (on_time_count / total_shipments) * 100 if total_shipments else 0
delay_rate = 100 - on_time_rate
avg_dist = dff['TRANSPORTATION_DISTANCE_IN_KM'].mean()

if page == "1. Executive Overview":
    st.markdown("## 📊 Executive Overview")
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 Total Shipments", f"{total_shipments:,}")
    c2.metric("🟢 On-Time Rate", f"{on_time_rate:.1f}%")
    c3.metric("🔴 Delay Rate", f"{delay_rate:.1f}%")
    c4.metric("🛣️ Avg. Distance", f"{avg_dist:.1f} km")
    st.markdown("<br>", unsafe_allow_html=True)

    r1c1, r1c2 = st.columns(2)
    fig1 = px.pie(dff, names='status', hole=0.5, title='1. On-Time vs. Delayed Split', color='status', color_discrete_map={'On-Time': COLORS['OnTime'], 'Delayed': COLORS['Delayed']})
    fig1.update_traces(textinfo='percent+label')
    r1c1.plotly_chart(clean_chart(fig1), use_container_width=True)
    
    monthly_vol = dff.groupby('Month').size().reset_index(name='Trips')
    fig2 = px.line(monthly_vol, x='Month', y='Trips', title='2. Monthly Shipment Volume Trend', markers=True)
    fig2.update_traces(line_color=COLORS['Primary'], fill='tozeroy', fillcolor='rgba(36,59,92,0.1)')
    r1c2.plotly_chart(clean_chart(fig2), use_container_width=True)

    r2c1, r2c2 = st.columns(2)
    monthly_status = dff.groupby(['Month', 'status']).size().reset_index(name='Count')
    fig3 = px.bar(monthly_status, x='Month', y='Count', color='status', barmode='group', title='3. Status Trend by Month', color_discrete_map={'On-Time': COLORS['OnTime'], 'Delayed': COLORS['Delayed']})
    r2c1.plotly_chart(clean_chart(fig3), use_container_width=True)
    
    top_routes = dff['Route'].value_counts().nlargest(10).reset_index()
    fig4 = px.bar(top_routes, x='count', y='Route', orientation='h', title='4. Top 10 Busiest Routes', color_discrete_sequence=[COLORS['Primary']])
    fig4.update_layout(yaxis={'categoryorder':'total ascending'})
    r2c2.plotly_chart(clean_chart(fig4), use_container_width=True)

elif page == "2. Delay Deep-Dive":
    st.markdown("## 🚨 Delay Deep-Dive")
    df_delay = dff[dff['status'] == 'Delayed']
    
    r1c1, r1c2 = st.columns(2)
    dist_stats = dff.groupby('Distance_Bucket').agg(Trips=('BookingID_Date', 'count')).reset_index()
    delay_dist_stats = df_delay.groupby('Distance_Bucket').agg(Delays=('BookingID_Date', 'count')).reset_index()
    dist_stats = pd.merge(dist_stats, delay_dist_stats, on='Distance_Bucket', how='left').fillna(0)
    dist_stats['Delay Rate %'] = (dist_stats['Delays'] / dist_stats['Trips'] * 100).fillna(0)
    
    fig5 = go.Figure()
    fig5.add_trace(go.Bar(x=dist_stats['Distance_Bucket'], y=dist_stats['Trips'], name='Total Trips', marker_color=COLORS['Primary']))
    fig5.add_trace(go.Scatter(x=dist_stats['Distance_Bucket'], y=dist_stats['Delay Rate %'], name='Delay %', yaxis='y2', mode='lines+markers', line=dict(color=COLORS['Warning'], width=3)))
    fig5.update_layout(title='5. Delay Rate by Distance Bucket', yaxis2=dict(overlaying='y', side='right', showgrid=False))
    r1c1.plotly_chart(clean_chart(fig5), use_container_width=True)

    veh_delay = df_delay['vehicleType'].value_counts().nlargest(8).reset_index()
    fig6 = px.bar(veh_delay, x='count', y='vehicleType', orientation='h', title='6. Delays by Vehicle Type', color_discrete_sequence=[COLORS['Delayed']])
    fig6.update_layout(yaxis={'categoryorder':'total ascending'})
    r1c2.plotly_chart(clean_chart(fig6), use_container_width=True)

    r2c1, r2c2 = st.columns(2)
    top_delay_routes = df_delay['Route'].value_counts().nlargest(10).reset_index()
    fig9 = px.treemap(top_delay_routes, path=['Route'], values='count', title='9. Top Problematic Routes', color_discrete_sequence=[COLORS['Delayed'], "#E57373"])
    r2c1.plotly_chart(clean_chart(fig9), use_container_width=True)

    monthly_delays = df_delay.groupby('Month').size().reset_index(name='Delays')
    fig8 = px.line(monthly_delays, x='Month', y='Delays', title='8. Delay Trend over Time', markers=True)
    fig8.update_traces(line_color=COLORS['Warning'])
    r2c2.plotly_chart(clean_chart(fig8), use_container_width=True)

elif page == "3. Customer & Supplier":
    st.markdown("## 🤝 Customer & Supplier")
    top_cust_share = (dff['customerNameCode'].value_counts().max() / total_shipments * 100) if total_shipments else 0
    st.metric("🏢 Customer Concentration (Risk Target: < 40%)", f"{top_cust_share:.1f}%")
    st.markdown("<br>", unsafe_allow_html=True)

    r1c1, r1c2 = st.columns(2)
    cust_share = dff['customerNameCode'].value_counts().nlargest(8).reset_index()
    fig11 = px.pie(cust_share, names='customerNameCode', values='count', hole=0.4, title='11. Volume by Top Customers')
    r1c1.plotly_chart(clean_chart(fig11), use_container_width=True)

    sup_stats = dff.groupby('supplierNameCode').agg(Trips=('BookingID_Date', 'count')).reset_index().nlargest(10, 'Trips')
    fig13 = px.bar(sup_stats, x='Trips', y='supplierNameCode', orientation='h', title='13. Top Suppliers', color_discrete_sequence=[COLORS['Accent']])
    fig13.update_layout(yaxis={'categoryorder':'total ascending'})
    r1c2.plotly_chart(clean_chart(fig13), use_container_width=True)

elif page == "4. Geographic Map View":
    st.markdown("## 🗺️ Geographic Map View")
    df_map = dff.dropna(subset=['Org_lat', 'Org_lon', 'TRANSPORTATION_DISTANCE_IN_KM'])
    fig15 = px.scatter_mapbox(df_map, lat="Org_lat", lon="Org_lon", size="TRANSPORTATION_DISTANCE_IN_KM", 
                              color_discrete_sequence=[COLORS['Primary']], mapbox_style="carto-positron", 
                              zoom=4, title="15. Origin Hubs Density")
    st.plotly_chart(fig15, use_container_width=True)

elif page == "5. Fleet & Operations":
    st.markdown("## 🚛 Fleet & Operations Analysis")
    short_haul = len(dff[dff['TRANSPORTATION_DISTANCE_IN_KM'] <= 100]) / total_shipments * 100 if total_shipments else 0
    active_veh = dff['vehicle_no'].nunique()
    
    c1, c2 = st.columns(2)
    c1.metric("🚀 % Short-Haul Trips (<100 km)", f"{short_haul:.1f}%")
    c2.metric("🚚 Unique Active Vehicles", f"{active_veh:,}")
    st.markdown("<br>", unsafe_allow_html=True)

    r1c1, r1c2 = st.columns(2)
    fleet_dist = dff['vehicleType'].value_counts().nlargest(10).reset_index()
    fig18 = px.bar(fleet_dist, x='count', y='vehicleType', orientation='h', title='18. Fleet Type Distribution (Bar Chart)', color_discrete_sequence=[COLORS['Primary']])
    fig18.update_layout(yaxis={'categoryorder':'total ascending'})
    r1c1.plotly_chart(clean_chart(fig18), use_container_width=True)

    fig19 = px.histogram(dff, x='TRANSPORTATION_DISTANCE_IN_KM', nbins=20, title='19. Distance Distribution', color_discrete_sequence=[COLORS['Accent']])
    r1c2.plotly_chart(clean_chart(fig19), use_container_width=True)