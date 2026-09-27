from flask import Flask, render_template, request
import mysql.connector
import folium
from folium.plugins import HeatMap

app = Flask(__name__)


def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="MYSQL1234$",
        database="bengaluru_startup_map"
    )


@app.route("/")
def home():

    search = request.args.get("search", "").strip()
    hiring = request.args.get("hiring", "").strip()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Base query
    query = "SELECT * FROM startups WHERE 1=1"
    params = []

    # Search filter
    if search:
        search_value = f"%{search}%"

        query += """
            AND (
                startup_name LIKE %s
                OR sector LIKE %s
                OR location LIKE %s
                OR open_roles LIKE %s
            )
        """

        params.extend([
            search_value,
            search_value,
            search_value,
            search_value
        ])

    # Who is Hiring filter
    if hiring == "Yes":
        query += " AND is_hiring = %s"
        params.append("Yes")

    cursor.execute(query, tuple(params))
    startups = cursor.fetchall()

    cursor.close()
    connection.close()


    # Create Bengaluru map
    startup_map = folium.Map(
        location=[12.9716, 77.5946],
        zoom_start=11
    )

    heat_data = []


    # Add startup markers
    for startup in startups:

        latitude = float(startup["latitude"])
        longitude = float(startup["longitude"])


        # Map popup - ONLY startup details
        popup = f"""
        <div style="
            width: 280px;
            padding: 10px;
            font-family: Arial, sans-serif;
            line-height: 1.5;
        ">

            <h3 style="
                margin: 0 0 12px 0;
                font-size: 20px;
            ">
                🚀 {startup['startup_name']}
            </h3>

            <p>
                <b>🏢 Sector</b><br>
                {startup['sector']}
            </p>

            <p>
                <b>📅 Founded</b><br>
                {startup['founded_year']}
            </p>

            <p>
                <b>📍 Location</b><br>
                {startup['location']}
            </p>

            <p>
                <b>💰 Funding Stage</b><br>
                {startup['funding_stage']}
            </p>

            <p>
                <b>💵 Funding</b><br>
                ₹{startup['funding_amount']} Cr
            </p>

        </div>
        """


        folium.Marker(
            location=[latitude, longitude],
            popup=popup,
            tooltip=startup["startup_name"]
        ).add_to(startup_map)


        heat_data.append([
            latitude,
            longitude
        ])


    # Add heatmap
    if heat_data:
        HeatMap(
            heat_data,
            radius=20,
            blur=15
        ).add_to(startup_map)


    # Convert map to HTML
    map_html = startup_map._repr_html_()


    # Send data to HTML
    return render_template(
        "index.html",
        startups=startups,
        map_html=map_html,
        search=search,
        hiring=hiring
    )


if __name__ == "__main__":
    app.run(debug=True)
