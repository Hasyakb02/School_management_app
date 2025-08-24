# config.py
import os

# Base directory
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Secret key for session management
SECRET_KEY = 'your-secret-key-change-in-production'

# Database configuration
SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'school.db')
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Upload configuration
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size

# config.py - Production settings
class ProductionConfig:
    DEBUG = False
    TESTING = False
    SECRET_KEY = 'trying-weste-your-time-your-very-secure-secret-key-change-this'  # Change this!
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')  # For production