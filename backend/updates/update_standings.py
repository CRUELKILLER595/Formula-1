from services.fastf1_service import Ergast
from services.firestore_services import db



def update_driver_standings():
 ergast= Ergast(result_type="pandas")
 for year in range(2022, 2027):
 
   response = ergast.get_driver_standings(season=year)

   standings = response.content[0]
   for row in standings.itertuples(index=False):
     firstName=row.givenName
     lastName=row.familyName
     Name=firstName+" "+lastName
     driver_id = row.driverId
     points = row.points
     position = row.position
     nationality=row.driverNationality
     wins=row.wins
     db.collection("driver_standings").document(f"{year}_{driver_id}").set({
        "year": year,
        "driver_id": driver_id,
        "points": points,
        "position": position,
        "nationality": nationality,
        "wins": wins,
        "name":Name

    })
def update_constructor_standings():
   ergast=Ergast(result_type="pandas")
   for year in range(2022,2027):
      response=ergast.get_constructor_standings(season=year)
      standings=response.content[0]
      for row in standings.itertuples(index=False):
         points=row.points
         Id=row.constructorId
         name=row.constructorName
         url=row.constructorUrl
         nat=row.constructorNationality
         db.collection("constructor_standings").document(f"{year}_{Id}").set({
         "year": year,
         "Constructor_id": Id,
        "Name": name,
        "url": url,
        "nationality": nat,
        "points":points,
        "position":0

        
    })