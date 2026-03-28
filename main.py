#!/usr/bin/env python3
"""
P6 Schedule Viewer — Entry Point
Run this file to start the application.

Usage:
    python main.py
    
Or drag and drop an XER file onto the window.
"""

import sys
import os

# Make sure the project root is in the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.main_window import main

if __name__ == "__main__":
    main()
