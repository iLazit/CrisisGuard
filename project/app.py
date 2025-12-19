import os

from flask import Flask, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from helpers import SQL, login_required, allowed_file

app = Flask(__name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

app.config["SESSION_PERMANENT"] = True
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

db = SQL("crisisguard.db")

@app.after_request
def after_request(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    session.clear()

    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = db.execute("SELECT * FROM users WHERE email = ?", email)

        if len(user) != 1 or not check_password_hash(user[0]["password"], password):
            return render_template("login.html", error="Invalid email or password")

        session["user_id"] = user[0]["id"]
        return redirect("/")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        email = request.form.get("email")
        if not email:
            return render_template("register.html", error="Must provide email")

        password = request.form.get("password")

        if password == "":
            return render_template("register.html", error="Password must not be empty")
        elif password != request.form.get("confirmation"):
            return render_template("register.html", error="Passwords much match")


        try:
            db.execute("INSERT INTO users (email, password) VALUES (?,?)", email, generate_password_hash(password))
        except ValueError:
            return render_template("register.html", error="Email has existing account")

        return render_template("login.html", message="Registered Successfully! Log In to continue")

    else:
        return render_template("register.html")
    
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/map")
def map():
    requests = db.execute("SELECT id, name, contact, lat, lng, emergency FROM requests")
    shelters = db.execute("SELECT id, shelter, name, contact, lat, lng FROM shelters")
    return render_template("map.html", requests=requests, shelters=shelters)

@app.route("/requests", methods=["GET", "POST"])
def create_requests():
    if request.method == "POST":
        name = request.form.get("name")
        if not name:
            return render_template("requests.html", error="Enter your name")
        
        phone = request.form.get("phone")
        if not phone:
            return render_template("requests.html", error="Missing Contact Number")
        
        emergency = request.form.get("emergency")
        if not emergency:
            return render_template("requests.html", error="Pick an emergency type")
        
        lat = request.form.get("latitude")
        lng = request.form.get("longitude")
        if not lat or not lng:
            return render_template("requests.html", error="Please select a location on the map")
        
        description = request.form.get("description")
        
        request_id = db.execute(
            "INSERT INTO requests(name, contact, lat, lng, desc, emergency) VALUES (?,?,?,?,?,?)",
            name, phone, lat, lng, description, emergency
        )
        
        if emergency in ["flood", "landslide"]:
            level = request.form.get("level")
            people = request.form.get("people")
            db.execute(
                "INSERT INTO disasters(request_id, level, people) VALUES (?,?,?)",
                request_id, level, people
            )
        elif emergency == "missing":
            mname = request.form.get("mname")
            mage = request.form.get("mage")
            gender = request.form.get("gender")
            db.execute(
                "INSERT INTO missing(request_id, name, age, gender) VALUES (?,?,?,?)",
                request_id, mname, mage, gender
            )
        elif emergency == "medical":
            condition = request.form.get("level")
            people = request.form.get("people")
            symptoms = request.form.get("mdescription") 
            db.execute(
                "INSERT INTO medical(request_id, condition, people, symptoms) VALUES (?,?,?,?)",
                request_id, condition, people, symptoms
            )
        elif emergency == "supplies":
            needs = request.form.getlist("needs[]")
            people = request.form.get("people")
            supply_id = db.execute(
                "INSERT INTO supplies(request_id, people) VALUES (?,?)",
                request_id, people
            )
            for need in needs:
                db.execute(
                    "INSERT INTO needs(supply_id, type) VALUES (?,?)",
                    supply_id, need
                )
        
        if "images[]" in request.files:
            UPLOAD_FOLDER = "static/uploads/requests"
            app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

            files = request.files.getlist("images[]")
            for file in files:
                if file and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    unique_name = f"{request_id}_{filename}"
                    file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
                    
                    file.save(file_path)
                    
                    db.execute(
                        "INSERT INTO request_images(request_id, filename) VALUES (?,?)",
                        request_id, unique_name
                    )
        
        return render_template("success.html", message="Request was successful! Please sit tight till our Crisis Guards reach out to you!")
    
    else:
        return render_template("requests.html")

@app.route("/requests/<int:request_id>")
def request_details(request_id):
    request_data = db.execute("SELECT * FROM requests WHERE id = ?", request_id)[0]

    if not request_data:
        return "Request not found", 404
    
    emergency = request_data["emergency"]
    emergency_data = None

    if emergency in ["flood", "landslide"]:
        emergency_data = db.execute("SELECT level, people FROM disasters WHERE request_id = ?", request_id)[0]
    elif emergency == "missing":
        emergency_data = db.execute("SELECT name, age, gender FROM missing WHERE request_id = ?", request_id)[0]
    elif emergency == "medical":
        emergency_data = db.execute("SELECT condition, people, symptoms FROM medical WHERE request_id = ?", request_id)[0]
    elif emergency == "supplies":
        emergency_data = db.execute("SELECT people, type FROM supplies JOIN needs on supplies.id = needs.supply_id WHERE supplies.request_id = ?", request_id)
    else:
        return "Emergency Not Found", 404
    
    images = db.execute("SELECT filename FROM request_images WHERE request_id = ?", request_id)

    return render_template("request_details.html", data=request_data, emergency_data = emergency_data, images=images)
 


@app.route("/guard")
def guard():
    return render_template("guard.html")

@app.route("/shelter", methods=["GET", "POST"])
@login_required
def shelter():
    if request.method == "POST":
        name = request.form.get("name")
        if not name:
            return render_template("shelter.html", error="Enter your name")
        
        phone = request.form.get("phone")
        if not phone:
            return render_template("shelter.html", error="Missing Contact Number")
        
        shelter = request.form.get("shelter")
        if not shelter:
            return render_template("shelter.html", error="Enter your shelter's name")
        
        lat = request.form.get("latitude")
        lng = request.form.get("longitude")
        if not lat or not lng:
            return render_template("shelter.html", error="Please select a location on the map")
        
        description = request.form.get("description")
        
        shelter_id = db.execute(
            "INSERT INTO shelters(shelter, name, contact, lat, lng, desc) VALUES (?,?,?,?,?,?)",
            shelter, name, phone, lat, lng, description
        )      
        
        if "images[]" in request.files:
            UPLOAD_FOLDER = "static/uploads/shelters"
            app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

            files = request.files.getlist("images[]")
            for file in files:
                if file and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    unique_name = f"{shelter_id}_{filename}"
                    file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
                    
                    file.save(file_path)
                    
                    db.execute(
                        "INSERT INTO shelter_images(shelter_id, filename) VALUES (?,?)",
                        shelter_id, unique_name
                    )
        
        return render_template("success.html", message="Your Shelter was registered succesfully")
    else:
        return render_template("shelter.html")
    
@app.route("/shelter/<int:shelter_id>")
def shelter_details(shelter_id):
    shelter_data = db.execute("SELECT * FROM shelters WHERE id = ?", shelter_id)[0]

    if not shelter_data:
        return "Request not found", 404
    
    images = db.execute("SELECT filename FROM shelter_images WHERE shelter_id = ?", shelter_id)
    
    return render_template("shelter_details.html", data=shelter_data, images=images)


# @app.route("/weather", methods=["GET", "POST"])
# def weather():
#     if request.method == "POST":
#         pass
#     else:
#         return render_template("weather.html")