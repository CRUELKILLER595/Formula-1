def generate_driver_summary(
    client,
    driver
):

    prompt = f"""

You are an F1 analyst.

Driver:
{driver["name"]}

Team:
{driver["team"]}

Nationality:
{driver["nationality"]}

Championships:
{driver.get("championships",0)}

Wins:
{driver.get("wins",0)}

Podiums:
{driver.get("podiums",0)}

ELO:
{driver.get("elo",0)}

Write:
- short career overview
- strengths
- current performance

Maximum 100 words.

"""

    response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt
)

    return response.text