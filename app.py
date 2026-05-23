import os
import hashlib
import time
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename

# Initialize Flask App
app = Flask(__name__, static_folder='static')

# Configure the app for database and file handling
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:1003vicky@localhost/land_register'

app.config['SECRET_KEY'] = 'your_secret_key'
app.config['UPLOAD_FOLDER'] = 'static/uploads/'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # Max file size 16MB

# Initialize database and other extensions
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Ensure the upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Allowed file extensions for document uploads
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}

# Function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# User model for Flask-Login
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    lands = db.relationship('Land', backref='owner', lazy=True)

# Land model for storing land records
class Land(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    land_number = db.Column(db.String(150), unique=True, nullable=False)

    # New owner-related fields
    owner_name = db.Column(db.String(100), nullable=False)
    father_name = db.Column(db.String(100), nullable=False)
    patta_number = db.Column(db.String(50), nullable=False)

    # Address fields
    country = db.Column(db.String(50), nullable=False)
    state = db.Column(db.String(50), nullable=False)
    district = db.Column(db.String(50), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)

    # Land info
    area = db.Column(db.String(50), nullable=False)
    details = db.Column(db.Text, nullable=False)

    # System fields
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    file_hash = db.Column(db.String(64))
    file_path = db.Column(db.String(150))
    file_size = db.Column(db.Integer)
    registration_date = db.Column(db.DateTime, default=db.func.current_timestamp())
    verified = db.Column(db.Boolean, default=False)
    blockchain_hash = db.Column(db.String(64))
    previous_hash = db.Column(db.String(64))
    blockchain_txid = db.Column(db.String(64))

# Block class for the Blockchain
class Block:
    def __init__(self, index, previous_hash, timestamp, data, file_hash, hash):
        self.index = index
        self.previous_hash = previous_hash
        self.timestamp = timestamp
        self.data = data
        self.file_hash = file_hash
        self.hash = hash

# Blockchain class
class Blockchain:
    def __init__(self):
        self.chain = []
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis_block = Block(0, "0", time.time(), "Genesis Block", "", self.hash_block(0, "0", time.time(), "Genesis Block", ""))
        self.chain.append(genesis_block)

    def add_block(self, data, file_hash,):
        last_block = self.chain[-1]
        new_index = last_block.index + 1
        new_timestamp = time.time()
        new_hash = self.hash_block(new_index, last_block.hash, new_timestamp, data, file_hash,)
        new_block = Block(new_index, last_block.hash, new_timestamp, data, file_hash, new_hash)
        self.chain.append(new_block)
        return new_block.hash  # Return the hash of the new block

    def hash_block(self, index, previous_hash, timestamp, data, file_hash,):
        block_string = f'{index}{previous_hash}{timestamp}{data}{file_hash}'.encode('utf-8')
        return hashlib.sha256(block_string).hexdigest()

# Set up Flask-Login user loader
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Route for user registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, password=hashed_password)
        try:
            db.session.add(new_user)
            db.session.commit()
            flash("Account created successfully", 'success')
            return redirect(url_for('login'))
        except:
            flash("Username already exists", 'danger')
    return render_template('register.html')

# Route for user login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash("Login successful", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash("Login failed. Check your credentials", 'danger')
    return render_template('login.html')

# Route to log out
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Route for the landing page
@app.route('/')
def index():
    return render_template('index.html')

# Route for user dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    lands = Land.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', lands=lands)

# Route for adding land records
@app.route('/add_land', methods=['GET', 'POST'])
@login_required
def add_land():
    if request.method == 'POST':
        owner_name = request.form['owner_name']
        father_name = request.form['father_name']
        patta_number = request.form['patta_number']
        country = request.form['country']
        state = request.form['state']
        district = request.form['district']
        area = request.form['area']
        pincode = request.form['pincode']
        details = request.form['details']

        
        # Handle file upload
        if 'document' not in request.files:
            flash('No file selected', 'danger')
            return redirect(request.url)
            
        file = request.files['document']
        if file.filename == '':
            flash('No file selected', 'danger')
            return redirect(request.url)
            
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Generate file hash and get file size
            file_hash = generate_file_hash(filepath)
            file_size = os.path.getsize(filepath) 
            last_land = Land.query.order_by(Land.id.desc()).first()

            # ✅ Step 2: Set previous hash
            if last_land and last_land.blockchain_hash:
                prev_hash = last_land.blockchain_hash
            else:
                # Use the genesis block hash as the previous hash for the first record
                prev_hash = blockchain.chain[0].hash
            # ✅ Step 3: Create new blockchain hash
            block_string = f"{details}{file_hash}{prev_hash}{time.time()}"
            new_hash = hashlib.sha256(block_string.encode()).hexdigest()    
            
            # Create land record
            land_number = generate_land_number()
            new_land = Land(
                land_number=land_number,
                owner_name=owner_name,
                father_name=father_name,
                patta_number=patta_number,
                country=country,
                state=state,
                district=district,
                area=area,
                pincode=pincode,
                details=details,
                user_id=current_user.id,
                file_hash=file_hash,
                file_path=filepath.replace('static/', ''),
                file_size=file_size,

                # ✅ ADD THESE
                blockchain_hash=new_hash,
                previous_hash=prev_hash,
                blockchain_txid=f"tx{int(time.time())}"
)           
            # ✅ Step 1: Get last record
            try:
                db.session.add(new_land)
                db.session.commit()
                
                # Add to blockchain
                block_hash = blockchain.add_block(details, file_hash)

                new_land.blockchain_hash = block_hash
                new_land.blockchain_txid = f"tx{int(time.time())}"
                db.session.commit()
                
                flash(f"Land record added with Land Number: {land_number}", 'success')
                return redirect(url_for('dashboard'))
            except Exception as e:
                db.session.rollback()
                os.remove(filepath)  # Clean up the uploaded file
                flash(f"Error adding land record: {str(e)}", 'danger')
        else:
            flash("Invalid file format. Only PDF, JPG, JPEG, PNG allowed.", 'danger')
    return render_template('add_land.html')

def generate_land_number():
    return f"LAND{int(time.time())}"

def generate_file_hash(filepath):
    hash_sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            hash_sha256.update(chunk)
    return hash_sha256.hexdigest()

# Route to view land details
@app.route('/land/<land_number>')
@login_required
def land(land_number):
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    if land.user_id != current_user.id and not current_user.is_admin:
        flash("You are not authorized to view this record", 'danger')
        return redirect(url_for('dashboard'))
    
    # Check file hash integrity
    if land.file_path:
        current_hash = generate_file_hash(os.path.join('static', land.file_path))
        land.hash_verified = (current_hash == land.file_hash)
    
    return render_template('land_details.html', land=land)

# Route to download document
@app.route('/download/<land_number>')
@login_required
def download(land_number):
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    if land.user_id != current_user.id and not current_user.is_admin:
        flash("You are not authorized to download this document", 'danger')
        return redirect(url_for('dashboard'))
    
    if not land.file_path:
        flash("No document attached to this land record", 'danger')
        return redirect(url_for('land', land_number=land_number))
    
    return send_from_directory(
        os.path.dirname(os.path.join('static', land.file_path)),
        os.path.basename(land.file_path),
        as_attachment=True
    )

# Route to verify file hash
@app.route('/verify-hash/<land_number>')
@login_required
def verify_hash(land_number):
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    if land.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    if not land.file_path:
        return jsonify({'success': False, 'message': 'No document attached'}), 404
    
    current_hash = generate_file_hash(os.path.join('static', land.file_path))
    verified = (current_hash == land.file_hash)
    
    return jsonify({
        'success': verified,
        'message': 'File integrity verified' if verified else 'File integrity check failed',
        'current_hash': current_hash,
        'stored_hash': land.file_hash
    })

# Route to edit an existing land record
@app.route('/edit_land/<land_number>', methods=['POST'])
@login_required
def edit_land(land_number):
    land = Land.query.filter_by(land_number=land_number).first_or_404()

    # Only the owner (or admin) can edit
    if land.user_id != current_user.id and not current_user.is_admin:
        flash("You are not authorized to edit this record", 'danger')
        return redirect(url_for('dashboard'))

    # Update text fields
    land.owner_name   = request.form['owner_name']
    land.father_name  = request.form['father_name']
    land.patta_number = request.form['patta_number']
    land.country      = request.form['country']
    land.state        = request.form['state']
    land.district     = request.form['district']
    land.pincode      = request.form['pincode']
    land.area         = request.form.get('area', land.area)
    land.details      = request.form['details']

    # Reset verification since details changed
    land.verified = False

    # Handle optional document replacement
    file = request.files.get('document')
    if file and file.filename != '' and allowed_file(file.filename):
        # Remove old file if it exists
        if land.file_path:
            old_path = os.path.join('static', land.file_path)
            if os.path.exists(old_path):
                os.remove(old_path)
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        land.file_hash = generate_file_hash(filepath)
        land.file_size = os.path.getsize(filepath)
        land.file_path = filepath.replace('static/', '')
        # Update blockchain hash for edited record
        prev_hash = land.previous_hash if land.previous_hash and land.previous_hash != "0" else blockchain.chain[0].hash
        block_string = f"{land.details}{land.file_hash}{prev_hash}{time.time()}"
        land.blockchain_hash = hashlib.sha256(block_string.encode()).hexdigest()

    try:
        db.session.commit()
        flash(f"Land record {land_number} updated successfully", 'success')
    except Exception as e:
        db.session.rollback()
        flash(f"Error updating record: {str(e)}", 'danger')

    return redirect(url_for('dashboard'))


# Admin login
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    # Create admin account if none exists
    admin = User.query.filter_by(is_admin=True).first()
    if not admin:
        hashed_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
        admin = User(username='admin', password=hashed_password, is_admin=True)
        db.session.add(admin)
        db.session.commit()
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username, is_admin=True).first()
        
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash("Admin login successful", 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid admin credentials", 'danger')
    
    return render_template('admin_login.html')

# Admin dashboard
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash("Unauthorized access", 'danger')
        return redirect(url_for('dashboard'))

    from datetime import date
    lands = Land.query.all()
    today_count = Land.query.filter(
        db.func.date(Land.registration_date) == date.today()
    ).count()
    return render_template('admin_dashboard.html', lands=lands, today_count=today_count)

# Admin verify document
@app.route('/admin/verify/<land_number>', methods=['POST'])
@login_required
def verify_document(land_number):
    if not current_user.is_admin:
        flash("Unauthorized action", 'danger')
        return redirect(url_for('dashboard'))
    
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    land.verified = True
    db.session.commit()
    flash(f"Land record {land_number} verified", 'success')
    return redirect(url_for('admin_dashboard'))

# Admin reject document
@app.route('/admin/reject/<land_number>', methods=['POST'])
@login_required
def reject_document(land_number):
    if not current_user.is_admin:
        flash("Unauthorized action", 'danger')
        return redirect(url_for('dashboard'))
    
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    land.verified = False
    db.session.commit()
    flash(f"Land record {land_number} rejected", 'danger')
    return redirect(url_for('admin_dashboard'))

# Admin download document
@app.route('/admin/download/<land_number>')
@login_required
def admin_download(land_number):
    if not current_user.is_admin:
        flash("Unauthorized action", 'danger')
        return redirect(url_for('dashboard'))
    
    land = Land.query.filter_by(land_number=land_number).first_or_404()
    if not land.file_path:
        flash("No document attached", 'danger')
        return redirect(url_for('admin_dashboard'))
    
    return send_from_directory(
        os.path.dirname(os.path.join('static', land.file_path)),
        os.path.basename(land.file_path),
        as_attachment=True
    )

# Initialize the blockchain
blockchain = Blockchain()

# Create database tables
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)