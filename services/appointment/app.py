from flask import Flask, request, jsonify
import config
app = Flask(__name__) 

def get_db_connection():
    return "Connected to db"




@app.get("/health") 
def get_health():
    return jsonify({"service" : "appointment" , "status" : "UP"}) ,200





if (__name__ == "__main__") :
    app.run(port=config.SERVICE_PORT)
