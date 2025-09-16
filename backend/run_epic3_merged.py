#!/usr/bin/env python3
"""
run_epic3_merged.py - Epic 3: Bicycle Parking & Amenities Finder (Merged)
This script runs Epic 3 using the merged epic1_app.py
"""

import os
import sys
from pathlib import Path

# Add current directory to Python path
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

# Import and run Epic 3 application from merged app
from epic1_app import app

if __name__ == "__main__":
    print("🚲 Starting Epic 3: Bicycle Parking & Amenities Finder (Merged)")
    print("📍 Server will be available at: http://127.0.0.1:9001")
    print("🗺️  Amenities page: http://127.0.0.1:9001/amenities")
    print("🔍 API endpoints:")
    print("   - /api/v3/amenities/search")
    print("   - /api/v3/amenities/by_type")
    print("   - /api/v3/amenities/all_types")
    print("\nPress Ctrl+C to stop the server")
    print("-" * 50)
    
    try:
        app.run(host="0.0.0.0", port=9001, debug=True)
    except KeyboardInterrupt:
        print("\n🛑 The server has been stopped")
    except Exception as e:
        print(f"❌ Error starting the server: {e}")
        sys.exit(1)
