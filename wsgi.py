"""
WSGI entry point cho Apache mod_wsgi
"""
import sys
import os

# Thêm đường dẫn dự án vào sys.path
project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

# Import Flask app
from app import app as application

if __name__ == "__main__":
    application.run()

