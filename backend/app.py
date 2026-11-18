from flask import Flask, render_template,jsonify
from services.firestore_services import db,firestore
import os
import requests
from flask_cors import CORS
from analytics.comparisions import compare_drivers
from analytics.graphs import generate_elo_graph
from analytics.ai import generate_driver_summary
from api.drivers import drivers_bp
from api.driver import driver_bp
from api.teams import teams_route
from api.team import team_route
from api.comparedrivers import compare_driver
from api.compareteams import compare_team
from api.circuits import circuits_route
from api.circuit import circuit_route
from api.schedule import schedule_route
from api.standings import driver_standings,constructor_standings
from api.news import news_route
from api.article import article_route
from api.ai import ai_bp
import os
from google import genai as gen
from dotenv import load_dotenv

load_dotenv()

# ==========================================================

# FLASK SETUP

# ==========================================================

app = Flask(__name__)
CORS(app)

# ==========================================================

# FIREBASE SETUP

# ==========================================================




# ==========================================================

# HOME

# ==========================================================
app.register_blueprint(drivers_bp)
app.register_blueprint(driver_bp)
app.register_blueprint(teams_route)
app.register_blueprint(team_route)
app.register_blueprint(compare_driver)
app.register_blueprint(compare_team)
app.register_blueprint(circuit_route)
app.register_blueprint(circuits_route)
app.register_blueprint(schedule_route)
app.register_blueprint(news_route)
app.register_blueprint(driver_standings)
app.register_blueprint(constructor_standings)
app.register_blueprint(article_route)
app.register_blueprint(ai_bp)

@app.route('/')
@app.route('/home')
def index():
 return(
   "message:Backend is running"
 )


# ==========================================================

# DRIVERS

# ==========================================================





   

# ==========================================================

# TEAMS

# ==========================================================







# ==========================================================

# CIRCUITS

# ==========================================================





# ==========================================================

# DRIVER COMPARISON

# ==========================================================



# ==========================================================

# TEAM COMPARISON

# ==========================================================







@app.route("/test")
def test():

    docs = db.collection("constructor_standings").stream()

    standings = []

    for doc in docs:
        standings.append(doc.to_dict())

    return jsonify(standings)


if __name__ == '__main__':
  app.run(debug=True)
