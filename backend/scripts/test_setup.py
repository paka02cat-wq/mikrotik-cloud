#!/usr/bin/env python3
"""
Simple test script to verify the setup is working correctly.
"""

import requests
import time
import os
from pathlib import Path

def test_health_endpoint():
    """Test the health endpoint"""
    try:
        response = requests.get("http://localhost:8000/health")
        if response.status_code == 200 and response.json().get("status") == "ok":
            print("✓ Health endpoint is working")
            return True
        else:
            print("✗ Health endpoint is not working")
            return False
    except Exception as e:
        print(f"✗ Health endpoint test failed: {e}")
        return False

def test_admin_endpoint():
    """Test the admin endpoint"""
    try:
        response = requests.get("http://localhost:8000/admin")
        if response.status_code == 200:
            print("✓ Admin endpoint is accessible")
            return True
        else:
            print("✗ Admin endpoint is not accessible")
            return False
    except Exception as e:
        print(f"✗ Admin endpoint test failed: {e}")
        return False

def main():
    print("Testing MikroTik MPESA Hotspot SaaS setup...")
    print("=" * 50)
    
    # Test health endpoint
    health_ok = test_health_endpoint()
    
    # Test admin endpoint
    admin_ok = test_admin_endpoint()
    
    print("=" * 50)
    if health_ok and admin_ok:
        print("✓ All tests passed! The setup is working correctly.")
        print("\nNext steps:")
        print("1. Visit http://localhost:8000/admin to access the admin panel")
        print("2. Use the seed script to add sample data: python backend/scripts/seed.py")
        print("3. Visit http://localhost:8000/docs for API documentation")
    else:
        print("✗ Some tests failed. Please check the application setup.")
        
if __name__ == "__main__":
    main()