import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz

from skyfield.api import load, Topos
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder


# -------------------------------------------------
# Streamlit Setup
# -------------------------------------------------
st.set_page_config(page_title="Planeten-Sichtbarkeit", layout="wide")
st.title("Planeten-Sichtbarkeit und Auf-/Untergänge")

st.write(
    "Diese App zeigt, welche Planeten (Merkur–Neptun) zu einer "
    "gewählten Zeit über dem Horizont stehen – inklusive "
    "Auf- und Untergangszeiten in lokaler Zeit."
)

# -------------------------------------------------
# Nutzereingaben
# -------------------------------------------------
city = st.text_input("Stadt eingeben", value="Berlin")

col1, col2 = st.columns(2)
with col1:
    date_input = st.date_input("Datum", value=datetime.now().date())
with col2:
    time_input = st.time_input("Uhrzeit", value=datetime.now().time())

# -------------------------------------------------
# Geocoding: Stadt → Koordinaten
# -------------------------------------------------
geolocator = Nominatim(user_agent="planet_app")

try:
    location_geo = geolocator.geocode(city)
except Exception:
    location_geo = None

if location_geo is None:
    st.error("Stadt konnte nicht gefunden werden.")
    st.stop()

lat = location_geo.latitude
lon = location_geo.longitude

# Zeitzone bestimmen
tf = TimezoneFinder()
timezone_str = tf.timezone_at(lat=lat, lng=lon)
tz = pytz.timezone(timezone_str)

st.success(
    f"Standort: {location_geo.address}\n\n"
    f"Koordinaten: {lat:.4f}, {lon:.4f}\n\n"
    f"Zeitzone: {timezone_str}"
)

# -------------------------------------------------
# Zeit vorbereiten
# -------------------------------------------------
local_dt = tz.localize(datetime.combine(date_input, time_input))
utc_dt = local_dt.astimezone(pytz.utc)

# Zeitraum für Auf-/Untergang (ganzer Tag)
start_local = tz.localize(datetime.combine(date_input, datetime.min.time()))
end_local = start_local + timedelta(days=1)

start_utc = start_local.astimezone(pytz.utc)
end_utc = end_local.astimezone(pytz.utc)

# -------------------------------------------------
# Skyfield Setup
# -------------------------------------------------
ts = load.timescale()
planets = load("de421.bsp")
earth = planets["earth"]

observer = earth + Topos(latitude_degrees=lat, longitude_degrees=lon)

planet_bodies = {
    "Merkur": planets["mercury"],
    "Venus": planets["venus"],
    "Mars": planets["mars"],
    "Jupiter": planets["jupiter barycenter"],
    "Saturn": planets["saturn barycenter"],
    "Uranus": planets["uranus barycenter"],
    "Neptun": planets["neptune barycenter"],
}


def altitude_deg(body, times):
    astrometric = observer.at(times).observe(body)
    alt, az, dist = astrometric.apparent().altaz()
    return alt.degrees


# -------------------------------------------------
# Berechnungen
# -------------------------------------------------
results = []

# Zeitpunkt für Sichtbarkeit
t_now = ts.from_datetime(utc_dt)

# Zeiten für Tagesverlauf
times_day = ts.utc(
    start_utc.year,
    start_utc.month,
    start_utc.day,
    np.linspace(0, 24, 300)
)

for name, body in planet_bodies.items():
    # Sichtbarkeit zur gewählten Zeit
    alt_now = altitude_deg(body, t_now)
    visible = "Ja" if alt_now > 0 else "Nein"

    # Auf- und Untergang
    alts = altitude_deg(body, times_day)

    rises = []
    sets = []

    for i in range(len(alts) - 1):
        if alts[i] < 0 and alts[i + 1] >= 0:
            rises.append(times_day[i + 1].utc_datetime())
        if alts[i] >= 0 and alts[i + 1] < 0:
            sets.append(times_day[i + 1].utc_datetime())

    rise_time = (
        rises[0].replace(tzinfo=pytz.utc).astimezone(tz).strftime("%H:%M")
        if rises else "—"
    )
    set_time = (
        sets[0].replace(tzinfo=pytz.utc).astimezone(tz).strftime("%H:%M")
        if sets else "—"
    )

    results.append(
        {
            "Planet": name,
            "Sichtbar": visible,
            "Aufgang (lokal)": rise_time,
            "Untergang (lokal)": set_time,
        }
    )

# -------------------------------------------------
# Ausgabe
# -------------------------------------------------
df = pd.DataFrame(results)
st.subheader("Ergebnisse")
st.dataframe(df, use_container_width=True)

st.caption(
    "Hinweis: Ein Planet kann an einem Tag keinen Auf- oder Untergang haben "
    "(z. B. immer über oder unter dem Horizont)."
)
