import sqlite3
from flask import redirect, render_template, session
from functools import wraps

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

class SQL:
    def __init__(self, db_path):
        self.db_path = db_path
    
    def execute(self, query, *args):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(query, args)

        if query.strip().upper().startswith("SELECT"):
            result = [dict(row) for row in cur.fetchall()]
        else:
            conn.commit()
            result = cur.lastrowid

        conn.close()
        return result
            
def login_required(f):

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("login")
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename):
    if "." not in filename:
        return False
    
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in ALLOWED_EXTENSIONS