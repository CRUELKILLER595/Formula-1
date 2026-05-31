from flask import Flask, render_template
import firebase_admin

from firebase_admin import credentials, firestore

from analytics.comparisions import compare_drivers
from analytics.graphs import generate_elo_graph

# ==========================================================

# FLASK SETUP

# ==========================================================

app = Flask(__name__)

# ==========================================================

# FIREBASE SETUP

# ==========================================================

cred = credentials.Certificate("firebase_key.json")

firebase_admin.initialize_app(cred)

db = firestore.client()

# ==========================================================

# HOME

# ==========================================================
def add_data():
    elo_history = {

    "VER": {
        "2021": 1850,
        "2022": 1920,
        "2023": 1990,
        "2024": 2040,
        "2025": 2070,
        "2026": 2050
    },

    "HAM": {
        "2021": 2100,
        "2022": 2050,
        "2023": 2020,
        "2024": 2010,
        "2025": 2080,
        "2026": 2100
    },

    "LEC": {
        "2021": 1750,
        "2022": 1840,
        "2023": 1850,
        "2024": 1870,
        "2025": 1890,
        "2026": 1900
    },

    "NOR": {
        "2021": 1700,
        "2022": 1740,
        "2023": 1780,
        "2024": 1840,
        "2025": 1870,
        "2026": 1880
    },

    "PIA": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1680,
        "2024": 1780,
        "2025": 1840,
        "2026": 1860
    },

    "RUS": {
        "2021": 1720,
        "2022": 1780,
        "2023": 1810,
        "2024": 1820,
        "2025": 1830,
        "2026": 1840
    },

    "ALO": {
        "2021": 1880,
        "2022": 1900,
        "2023": 1940,
        "2024": 1930,
        "2025": 1940,
        "2026": 1950
    },

    "SAI": {
        "2021": 1720,
        "2022": 1770,
        "2023": 1780,
        "2024": 1790,
        "2025": 1800,
        "2026": 1800
    },

    "PER": {
        "2021": 1750,
        "2022": 1800,
        "2023": 1820,
        "2024": 1800,
        "2025": 1780,
        "2026": 1780
    },

    "GAS": {
        "2021": 1700,
        "2022": 1710,
        "2023": 1715,
        "2024": 1718,
        "2025": 1720,
        "2026": 1720
    },

    "ALB": {
        "2021": 1600,
        "2022": 1650,
        "2023": 1680,
        "2024": 1695,
        "2025": 1705,
        "2026": 1710
    },

    "OCO": {
        "2021": 1690,
        "2022": 1700,
        "2023": 1705,
        "2024": 1695,
        "2025": 1700,
        "2026": 1700
    },

    "HUL": {
        "2021": 1650,
        "2022": 1650,
        "2023": 1660,
        "2024": 1670,
        "2025": 1675,
        "2026": 1680
    },

    "TSU": {
        "2021": 1550,
        "2022": 1600,
        "2023": 1630,
        "2024": 1650,
        "2025": 1660,
        "2026": 1670
    },

    "ANT": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1500,
        "2025": 1620,
        "2026": 1660
    },

    "LAW": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1540,
        "2024": 1580,
        "2025": 1620,
        "2026": 1640
    },

    "BEA": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1560,
        "2025": 1600,
        "2026": 1620
    },

    "BOR": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1550,
        "2025": 1580,
        "2026": 1600
    },

    "HAD": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1530,
        "2025": 1560,
        "2026": 1580
    },

    "STR": {
        "2021": 1600,
        "2022": 1580,
        "2023": 1570,
        "2024": 1565,
        "2025": 1560,
        "2026": 1560
    },

    "COL": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1530,
        "2025": 1540,
        "2026": 1550
    },

    "LIN": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1520,
        "2025": 1530,
        "2026": 1540
    }
}
    team_images = {

    "FER": {
        "imageUrl": "/static/images/teams/ferrari.png"
    },

    "MER": {
        "imageUrl": "/static/images/teams/mercedes.png"
    },

    "MCL": {
        "imageUrl": "/static/images/teams/mclaren.png"
    },

    "RBR": {
        "imageUrl": "/static/images/teams/redbull.png"
    },

    "AMR": {
        "imageUrl": "/static/images/teams/astonmartin.png"
    },

    "WIL": {
        "imageUrl": "/static/images/teams/williams.png"
    },

    "ALP": {
        "imageUrl": "/static/images/teams/Alpine.png"
    },

    "HAA": {
        "imageUrl": "/static/images/teams/haas.png"
    },

    "RB": {
        "imageUrl": "/static/images/teams/racingbulls.png"
    },

    "AUD": {
        "imageUrl": "/static/images/teams/audi.png"
    },

    "CAD": {
        "imageUrl": "/static/images/teams/cadillac.png"
    }
}

    for team_id, data in team_images.items():

     db.collection("teams").document(team_id).update(data)

     print("Team images uploaded")
    for driver_id, history in elo_history.items():

     db.collection("drivers").document(driver_id).update({

        "elo": history["2026"],

        "peak_elo": max(history.values()),

        "elo_history": history

    })
@app.route('/')
@app.route('/home')
def index():
 return render_template("index.html")


# ==========================================================

# DRIVERS

# ==========================================================

@app.route('/drivers')
def drivers():

  
 drivers = []

 for doc in db.collection("drivers").stream():

    driver = doc.to_dict()

    driver["id"] = doc.id

    drivers.append(driver)

 return render_template(

    "drivers.html",

    drivers=drivers

)


@app.route("/drivers/<driver_id>")
def driver(driver_id):

 doc = db.collection(
    "drivers"
).document(driver_id).get()

 if not doc.exists:

    return "Driver not found", 404

 driver = doc.to_dict()

 if "elo_history" in driver:

    generate_elo_graph(

        driver["elo_history"],

        driver["name"],

        driver_id

    )

 return render_template(

    "driver.html",

    driver=driver,

    driver_id=driver_id

)


# ==========================================================

# TEAMS

# ==========================================================

@app.route("/teams")
def teams():

 teams = []

 for doc in db.collection("teams").stream():

    team = doc.to_dict()

    team["id"] = doc.id

    teams.append(team)

 return render_template(

    "teams.html",

    teams=teams

)


@app.route("/teams/<team_id>")
def team(team_id):


 doc = db.collection(
    "teams"
).document(team_id).get()

 if not doc.exists:

    return "Team not found", 404

 team = doc.to_dict()

 return render_template(

    "team.html",

    team=team

)


# ==========================================================

# CIRCUITS

# ==========================================================

@app.route('/circuits')
def circuits():


 circuits = []

 for doc in db.collection(
    "circuits"
).stream():

    circuit = doc.to_dict()

    circuit["id"] = doc.id

    circuits.append(circuit)

 return render_template(

    "circuits.html",

    circuits=circuits

)


@app.route("/circuits/<circuit_id>")
def circuit(circuit_id):


 doc = db.collection(
    "circuits"
).document(circuit_id).get()

 if not doc.exists:

    return "Circuit not found", 404

 circuit = doc.to_dict()

 return render_template(

    "circuit.html",

    circuit=circuit

)


# ==========================================================

# DRIVER COMPARISON

# ==========================================================

@app.route(
"/compare/drivers/<id1>/<id2>"
)
def compare_driver(id1, id2):


 driver1 = db.collection(
    "drivers"
).document(id1).get().to_dict()

 driver2 = db.collection(
    "drivers"
).document(id2).get().to_dict()

 comparison_df = compare_drivers(

    driver1,

    driver2

)

 return render_template(

    "compare_drivers.html",

    driver1=driver1,

    driver2=driver2,

    comparison_df=
    comparison_df.to_html(
        index=False
    )
)


# ==========================================================

# TEAM COMPARISON

# ==========================================================

@app.route(
"/compare/teams/<id1>/<id2>"
)
def compare_team(id1, id2):


 team1 = db.collection(
    "teams"
).document(id1).get().to_dict()

 team2 = db.collection(
    "teams"
).document(id2).get().to_dict()

 return render_template(

    "compare_teams.html",

    team1=team1,

    team2=team2

)

# ==========================================================

# MAIN

# ==========================================================

if __name__ == '__main__':

 app.run(debug=True)
 add_data()