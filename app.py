from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import hashlib
import json
import random
import string
from time import time
from uuid import uuid4

app = Flask(__name__)

# Configure SQLite Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///vehicle_registry.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database Models
class Vehicle(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    vin = db.Column(db.String(17), unique=True, nullable=False)
    owner = db.Column(db.String(100), nullable=False)
    make = db.Column(db.String(50), nullable=False)
    model = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    history = db.Column(db.Text, default="")

    def get_vehicle_age(self):
        current_year = time() // (365 * 24 * 3600) + 1970
        return int(current_year) - self.year

    def to_dict(self):
        return {
            'id': self.id,
            'vin': self.vin,
            'owner': self.owner,
            'make': self.make,
            'model': self.model,
            'year': self.year,
            'age': self.get_vehicle_age(),
            'history': self.history.split(",") if self.history else []
        }

class Blockchain(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    index = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.Float, nullable=False)
    transactions = db.Column(db.Text, nullable=False)
    previous_hash = db.Column(db.String(64), nullable=False)

# Initialize the database
with app.app_context():
    db.create_all()

# Generate a random VIN
def generate_vin():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=17))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register_vehicle():
    data = request.json
    vin = generate_vin()
    
    existing_vehicle = Vehicle.query.filter_by(vin=vin).first()
    if existing_vehicle:
        return jsonify({"error": "Vehicle already registered."}), 400
    
    vehicle = Vehicle(id=str(uuid4()), vin=vin, owner=data['owner'], make=data['make'], model=data['model'], year=int(data['year']))
    db.session.add(vehicle)
    db.session.commit()

    blockchain_entry = Blockchain(
        index=len(Blockchain.query.all()) + 1,
        timestamp=time(),
        transactions=json.dumps({"vin": vin, "owner": data['owner']}),
        previous_hash="1" if Blockchain.query.count() == 0 else hashlib.sha256(json.dumps(Blockchain.query.order_by(Blockchain.id.desc()).first().to_dict(), sort_keys=True).encode()).hexdigest()
    )
    db.session.add(blockchain_entry)
    db.session.commit()

    return jsonify(vehicle.to_dict())

@app.route('/transfer', methods=['POST'])
def transfer_ownership():
    data = request.json
    vehicle = Vehicle.query.filter_by(vin=data['vin']).first()

    if not vehicle:
        return jsonify({"error": "Vehicle not found."}), 404

    vehicle.history += f",{vehicle.owner}" if vehicle.history else vehicle.owner
    vehicle.owner = data['new_owner']
    db.session.commit()

    blockchain_entry = Blockchain(
        index=len(Blockchain.query.all()) + 1,
        timestamp=time(),
        transactions=json.dumps({"vin": data['vin'], "new_owner": data['new_owner']}),
        previous_hash=hashlib.sha256(json.dumps(Blockchain.query.order_by(Blockchain.id.desc()).first().to_dict(), sort_keys=True).encode()).hexdigest()
    )
    db.session.add(blockchain_entry)
    db.session.commit()

    return jsonify(vehicle.to_dict())

@app.route('/get_vehicle', methods=['POST'])
def get_vehicle():
    data = request.json
    vehicle = Vehicle.query.filter_by(vin=data['vin']).first()
    
    if not vehicle:
        return jsonify({"error": "Vehicle not found."}), 404
    
    return jsonify(vehicle.to_dict())

@app.route('/get_blockchain', methods=['GET'])
def get_blockchain():
    blockchain = Blockchain.query.all()
    return jsonify([{
        "index": block.index,
        "timestamp": block.timestamp,
        "transactions": json.loads(block.transactions),
        "previous_hash": block.previous_hash
    } for block in blockchain])

if __name__ == '__main__':
    app.run(debug=True)
