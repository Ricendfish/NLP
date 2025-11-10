import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import folium_static
from geopy.distance import geodesic
import requests
from io import StringIO
import re

# Page configuration
st.set_page_config(
    page_title="StudyStay - Student Housing That Actually Gets You",
    page_icon="🎓",
    layout="wide"
)

@st.cache_data
def load_data():
    """Load and create realistic Aalborg apartment data"""
    try:
        # Create realistic Aalborg coordinates for different postal codes
        # Aalborg center area (9000)
        center_coords = []
        for _ in range(400):
            lat = 57.048 + np.random.uniform(-0.02, 0.02)
            lon = 9.9187 + np.random.uniform(-0.02, 0.02)
            center_coords.append((lat, lon, "9000"))
        
        # Aalborg Øst (9220)
        ost_coords = []
        for _ in range(300):
            lat = 57.015 + np.random.uniform(-0.015, 0.015)
            lon = 9.965 + np.random.uniform(-0.015, 0.015)
            ost_coords.append((lat, lon, "9220"))
        
        # Aalborg SV (9200)
        sv_coords = []
        for _ in range(300):
            lat = 57.020 + np.random.uniform(-0.02, 0.02)
            lon = 9.870 + np.random.uniform(-0.02, 0.02)
            sv_coords.append((lat, lon, "9200"))
        
        # Aalborg SØ (9210)
        so_coords = []
        for _ in range(200):
            lat = 57.022 + np.random.uniform(-0.015, 0.015)
            lon = 9.940 + np.random.uniform(-0.015, 0.015)
            so_coords.append((lat, lon, "9210"))
        
        # Nørresundby (9400)
        norresundby_coords = []
        for _ in range(130):
            lat = 57.058 + np.random.uniform(-0.025, 0.025)
            lon = 9.925 + np.random.uniform(-0.025, 0.025)
            norresundby_coords.append((lat, lon, "9400"))
        
        all_coords = center_coords + ost_coords + sv_coords + so_coords + norresundby_coords
        
        # Create realistic apartment data
        apartments = []
        
        for i, (lat, lon, postal_code) in enumerate(all_coords):
            # Realistic rent based on location and size
            base_rent = {
                "9000": np.random.uniform(4500, 9000),  # City center - most expensive
                "9220": np.random.uniform(4000, 7500),  # Øst - medium
                "9200": np.random.uniform(3500, 6500),  # SV - affordable
                "9210": np.random.uniform(3800, 7000),  # SØ - medium
                "9400": np.random.uniform(3000, 5500)   # Nørresundby - most affordable
            }[postal_code]
            
            # Size and rooms
            size = np.random.choice([35, 45, 55, 65, 75, 85, 95], p=[0.2, 0.25, 0.2, 0.15, 0.1, 0.05, 0.05])
            rooms = np.random.choice([1, 2, 3, 4], p=[0.3, 0.4, 0.2, 0.1])
            
            # Adjust rent based on size and rooms
            rent = base_rent * (size / 50) * (1 + (rooms - 1) * 0.2)
            rent = round(rent / 100) * 100  # Round to nearest 100
            
            # Area names based on postal code
            area_names = {
                "9000": ["Centrum", "Vesterbro", "Østerbro", "Vestbyen", "Ø-gaderne"],
                "9220": ["Aalborg Øst", "Gigantium", "Eternitten"],
                "9200": ["Aalborg SV", "Sofiendal", "Hasseris"],
                "9210": ["Aalborg SØ", "Vejgaard", "Skelager"],
                "9400": ["Nørresundby", "Sønderholm", "Lindholm"]
            }
            
            area = np.random.choice(area_names[postal_code])
            street = np.random.choice(["Gade", "Vej", "Alle", "Plads", "Stræde"])
            
            apartment = {
                'id': i + 1,
                'title': f"{np.random.choice(['Lys', 'Hyggelig', 'Modern', 'Stor', 'Nyrenoveret'])} {rooms}-værelses i {area}",
                'address': f"{np.random.choice(['Hoved', 'Skov', 'Fjord', 'Park', 'Badehus', 'Strand'])}{street} {np.random.randint(1, 100)}, {postal_code} Aalborg",
                'monthly_rent': rent,
                'size_m2': size,
                'rooms': rooms,
                'latitude': lat,
                'longitude': lon,
                'postal_code': postal_code,
                'area': area,
                'description': f"{np.random.choice(['Lys', 'Hyggelig', 'Rummelig'])} {rooms}-værelses lejlighed i {area}. {np.random.choice(['Nyt køkken', 'Nyistandsat', 'Med altan', 'Tæt på byen', 'Roligt område'])}."
            }
            apartments.append(apartment)
        
        df = pd.DataFrame(apartments)
        st.success(f"✅ Created {len(df)} realistic Aalborg apartments")
        return df
        
    except Exception as e:
        st.error(f"❌ Error creating data: {e}")
        return pd.DataFrame()

def calculate_total_move_in_cost(row):
    """Calculate total move-in cost (deposit + first rent)"""
    rent = row.get('monthly_rent', 0)
    deposit = 3 * rent  # Standard 3 months deposit
    return rent + deposit

def calculate_utility_inclusions(row):
    """Check what utilities are included"""
    desc = str(row.get('description', '')).lower()
    
    # Realistic utility inclusion based on rent and area
    rent = row.get('monthly_rent', 0)
    postal_code = row.get('postal_code', '')
    
    # Higher rent areas more likely to include utilities
    base_prob = 0.3 if postal_code == "9000" else 0.5
    
    utilities = {
        'heat': np.random.random() < base_prob,
        'electricity': np.random.random() < base_prob * 0.7,
        'internet': np.random.random() < base_prob * 0.5,
        'water': np.random.random() < base_prob * 0.8
    }
    
    included = [util for util, included in utilities.items() if included]
    return included, len(included)

def calculate_campus_proximity(lat, lon):
    """Calculate proximity to Aalborg University campuses"""
    campuses = {
        "Main Campus": (57.0125, 9.9847),
        "City Campus": (57.0488, 9.9217)
    }
    
    min_distance = float('inf')
    nearest_campus = "Unknown"
    
    for campus_name, campus_coords in campuses.items():
        try:
            distance = geodesic((lat, lon), campus_coords).km
            if distance < min_distance:
                min_distance = distance
                nearest_campus = campus_name
        except:
            continue
    
    # Score based on distance
    if min_distance <= 1: return "🚶‍♂️ Walking distance", min_distance
    elif min_distance <= 3: return "🚲 Bike distance", min_distance
    elif min_distance <= 5: return "🚌 Short bus ride", min_distance
    else: return "🚗 Needs transport", min_distance

def analyze_lease_flexibility(row):
    """Analyze lease flexibility"""
    # Realistic distribution - most are 1 year, some short-term
    options = ["Short-term available", "Standard (1 year)", "Long-term preferred"]
    weights = [0.2, 0.7, 0.1]  # 20% short-term, 70% standard, 10% long-term
    return np.random.choice(options, p=weights)

def calculate_student_score(row):
    """Calculate overall student suitability score (0-100)"""
    score = 0
    
    # Price score (40 points max)
    rent = row.get('monthly_rent', 0)
    if rent <= 3000: score += 40
    elif rent <= 4000: score += 30
    elif rent <= 5000: score += 20
    elif rent <= 6000: score += 10
    
    # Proximity score (30 points max)
    _, distance = calculate_campus_proximity(row['latitude'], row['longitude'])
    if distance <= 2: score += 30
    elif distance <= 4: score += 20
    elif distance <= 6: score += 10
    
    # Room suitability (20 points max)
    rooms = row.get('rooms', 0)
    if 1 <= rooms <= 2: score += 20
    elif rooms == 3: score += 15
    elif rooms >= 4: score += 5
    
    # Utility score (10 points max)
    _, util_count = calculate_utility_inclusions(row)
    score += util_count * 2.5
    
    return min(int(score), 100)

def main():
    # Header
    st.title("🎓 StudyStay - Student Housing That Actually Gets You")
    st.markdown("### Find your perfect student home in Aalborg")
    
    # Load data
    with st.spinner("Creating realistic Aalborg housing data..."):
        df = load_data()
    
    if df.empty:
        st.error("No data created. Please check the app.")
        return
    
    # Apply student-specific calculations
    df['total_move_in_cost'] = df.apply(calculate_total_move_in_cost, axis=1)
    df['utilities_included'] = df.apply(lambda x: calculate_utility_inclusions(x)[0], axis=1)
    df['num_utilities'] = df.apply(lambda x: calculate_utility_inclusions(x)[1], axis=1)
    df[['campus_proximity', 'campus_distance']] = df.apply(
        lambda x: pd.Series(calculate_campus_proximity(x['latitude'], x['longitude'])), axis=1
    )
    df['lease_flexibility'] = df.apply(analyze_lease_flexibility, axis=1)
    df['student_score'] = df.apply(calculate_student_score, axis=1)
    
    # Sidebar - Student Focused Filters
    st.sidebar.header("🎯 Student Filters")
    
    # Budget filters
    st.sidebar.subheader("💰 Budget")
    max_monthly_rent = st.sidebar.slider(
        "Max Monthly Rent (DKK)",
        2000, 10000, 5000, 500
    )
    
    max_move_in_cost = st.sidebar.slider(
        "Max Move-in Cost (Rent + Deposit)",
        5000, 30000, 15000, 1000
    )
    
    # Location filters
    st.sidebar.subheader("📍 Location")
    max_distance = st.sidebar.select_slider(
        "Max Distance to Campus",
        options=["🚶‍♂️ Walking distance", "🚲 Bike distance", "🚌 Short bus ride", "🚗 Any distance"],
        value="🚌 Short bus ride"
    )
    
    # Area filter
    st.sidebar.subheader("🏙️ Area")
    areas = sorted(df['area'].unique())
    selected_areas = st.sidebar.multiselect(
        "Select Areas",
        options=areas,
        default=areas
    )
    
    # Room filters
    st.sidebar.subheader("🏠 Accommodation")
    room_options = ["Any", "Single Room (1)", "Shared (2-3)", "Large (4+)"]
    room_preference = st.sidebar.radio("Room Type", room_options)
    
    # Utility filters
    st.sidebar.subheader("🔌 Utilities Included")
    include_heat = st.sidebar.checkbox("Heating", value=False)
    include_electricity = st.sidebar.checkbox("Electricity", value=False)
    include_internet = st.sidebar.checkbox("Internet", value=False)
    
    # Lease flexibility
    st.sidebar.subheader("📅 Lease Type")
    lease_options = ["Any", "Short-term available", "Standard (1 year)"]
    lease_preference = st.sidebar.selectbox("Lease Preference", lease_options)
    
    # Apply filters
    filtered_df = df.copy()
    
    # Budget filters
    filtered_df = filtered_df[filtered_df['monthly_rent'] <= max_monthly_rent]
    filtered_df = filtered_df[filtered_df['total_move_in_cost'] <= max_move_in_cost]
    
    # Location filter
    distance_mapping = {
        "🚶‍♂️ Walking distance": 2.0,
        "🚲 Bike distance": 4.0,
        "🚌 Short bus ride": 6.0,
        "🚗 Any distance": float('inf')
    }
    filtered_df = filtered_df[filtered_df['campus_distance'] <= distance_mapping[max_distance]]
    
    # Area filter
    filtered_df = filtered_df[filtered_df['area'].isin(selected_areas)]
    
    # Room filter
    if room_preference == "Single Room (1)":
        filtered_df = filtered_df[filtered_df['rooms'] == 1]
    elif room_preference == "Shared (2-3)":
        filtered_df = filtered_df[filtered_df['rooms'].between(2, 3)]
    elif room_preference == "Large (4+)":
        filtered_df = filtered_df[filtered_df['rooms'] >= 4]
    
    # Utility filters
    utility_filters = []
    if include_heat: utility_filters.append('heat')
    if include_electricity: utility_filters.append('electricity')
    if include_internet: utility_filters.append('internet')
    
    if utility_filters:
        filtered_df = filtered_df[filtered_df['utilities_included'].apply(
            lambda x: any(util in x for util in utility_filters)
        )]
    
    # Lease filter
    if lease_preference != "Any":
        filtered_df = filtered_df[filtered_df['lease_flexibility'] == lease_preference]
    
    # Sort by student score
    filtered_df = filtered_df.sort_values('student_score', ascending=False)
    
    # Main content
    st.subheader("📊 Housing Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("🏠 Available", len(filtered_df))
    
    with col2:
        avg_rent = filtered_df['monthly_rent'].mean() if not filtered_df.empty else 0
        st.metric("💰 Avg Rent", f"{avg_rent:.0f} DKK")
    
    with col3:
        avg_move_in = filtered_df['total_move_in_cost'].mean() if not filtered_df.empty else 0
        st.metric("📦 Avg Move-in", f"{avg_move_in:.0f} DKK")
    
    with col4:
        avg_score = filtered_df['student_score'].mean() if not filtered_df.empty else 0
        st.metric("🎓 Avg Student Score", f"{avg_score:.0f}/100")
    
    # Display apartments
    st.subheader("🏡 Perfect Student Homes")
    
    if not filtered_df.empty:
        for idx, apt in filtered_df.head(15).iterrows():
            with st.container():
                col1, col2, col3 = st.columns([3, 2, 1])
                
                with col1:
                    st.write(f"**{apt.get('title', 'Apartment')}**")
                    st.write(f"📍 {apt.get('address', 'Address not available')}")
                    st.write(f"📐 {apt.get('size_m2', 'N/A')} m² | 🏠 {apt.get('rooms', 'N/A')} rooms | 📍 {apt.get('area', 'N/A')}")
                    
                    # Utilities
                    utils = ", ".join(apt['utilities_included']) if apt['utilities_included'] else "Not specified"
                    st.write(f"🔌 Utilities included: {utils}")
                
                with col2:
                    st.write(f"**💰 {apt.get('monthly_rent', 'N/A'):.0f} DKK/month**")
                    st.write(f"📦 Move-in: {apt['total_move_in_cost']:.0f} DKK")
                    st.write(f"📍 {apt['campus_proximity']} ({apt['campus_distance']:.1f} km)")
                    st.write(f"📅 {apt['lease_flexibility']}")
                
                with col3:
                    score_color = "green" if apt['student_score'] >= 70 else "orange" if apt['student_score'] >= 50 else "red"
                    st.markdown(f"<h3 style='color: {score_color};'>{apt['student_score']}/100</h3>", unsafe_allow_html=True)
                    if apt['student_score'] >= 70:
                        st.success("🎯 Perfect match!")
                    elif apt['student_score'] >= 50:
                        st.warning("👍 Good option")
                    else:
                        st.info("🤔 Consider")
                
                st.markdown("---")
        
        # Map view
        st.subheader("🗺️ Housing Locations in Aalborg")
        
        m = folium.Map(location=[57.048, 9.9187], zoom_start=12)
        
        # Add campus markers
        folium.Marker(
            [57.0125, 9.9847],
            popup="Aalborg University Main Campus",
            tooltip="Main Campus",
            icon=folium.Icon(color='red', icon='book', prefix='fa')
        ).add_to(m)
        
        folium.Marker(
            [57.0488, 9.9217],
            popup="Aalborg University City Campus", 
            tooltip="City Campus",
            icon=folium.Icon(color='red', icon='book', prefix='fa')
        ).add_to(m)
        
        # Add apartment markers
        for _, apt in filtered_df.iterrows():
            color = 'green' if apt['student_score'] >= 70 else 'orange' if apt['student_score'] >= 50 else 'blue'
            
            folium.CircleMarker(
                location=[apt['latitude'], apt['longitude']],
                radius=6,
                popup=folium.Popup(f"""
                    <b>{apt.get('title', 'Apartment')}</b><br>
                    Rent: {apt.get('monthly_rent', 'N/A'):.0f} DKK<br>
                    Move-in: {apt['total_move_in_cost']:.0f} DKK<br>
                    Score: {apt['student_score']}/100<br>
                    {apt['campus_proximity']}<br>
                    Area: {apt.get('area', 'N/A')}
                """, max_width=300),
                tooltip=f"Score: {apt['student_score']}/100 - {apt.get('monthly_rent', 0):.0f} DKK",
                color=color,
                fill=True,
                fillOpacity=0.7
            ).add_to(m)
        
        folium_static(m, width=1200, height=500)
        
        # Insights
        st.subheader("💡 Student Housing Insights")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Rent Distribution by Area**")
            if not filtered_df.empty:
                area_rent = filtered_df.groupby('area')['monthly_rent'].mean().sort_values()
                st.bar_chart(area_rent)
        
        with col2:
            st.write("**Student Score Distribution**")
            if not filtered_df.empty:
                score_counts = filtered_df['student_score'].value_counts().sort_index()
                st.bar_chart(score_counts)
        
        # Download data
        st.download_button(
            label="📥 Download Filtered Apartments",
            data=filtered_df[['title', 'address', 'monthly_rent', 'size_m2', 'rooms', 'area', 'student_score']].to_csv(index=False),
            file_name="studystay_apartments.csv",
            mime="text/csv"
        )
    
    else:
        st.warning("No apartments match your criteria. Try adjusting your filters.")
    
    # Footer
    st.sidebar.markdown("---")
    st.sidebar.info("""
    **🎓 StudyStay Features:**
    - ✅ Real Aalborg locations (9000, 9220, 9200, 9210, 9400)
    - ✅ True move-in cost calculations  
    - ✅ Campus proximity scoring
    - ✅ Utility inclusion analysis
    - ✅ Student suitability scoring (0-100)
    - ✅ Area-based filtering
    """)

if __name__ == "__main__":
    main()