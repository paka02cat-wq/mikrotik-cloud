#!/usr/bin/env python
"""
Create a Super Admin user for the MikroTik M-Pesa SaaS platform.
This script creates the first super admin account with full platform access.
"""

import sys
import os

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.db import create_admin_user
from app.routers.auth import hash_password

def create_super_admin():
    print("=" * 60)
    print("Create Super Admin User")
    print("=" * 60)
    
    username = input("Username (default: superadmin): ").strip() or "superadmin"
    email = input("Email (default: admin@example.com): ").strip() or "admin@example.com"
    
    # Get password with confirmation
    import getpass
    while True:
        password = getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8:
            print("❌ Password must be at least 8 characters")
            continue
        
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("❌ Passwords do not match")
            continue
        
        break
    
    print("\n📝 Creating super admin user...")
    
    try:
        password_hash = hash_password(password)
        user_id = create_admin_user(
            username=username,
            email=email,
            password_hash=password_hash,
            role="super_admin",
            tenant_id=None
        )
        
        print(f"\n✅ Super Admin created successfully!")
        print(f"   User ID: {user_id}")
        print(f"   Username: {username}")
        print(f"   Email: {email}")
        print(f"   Role: super_admin")
        print(f"\n🌐 Login at: http://localhost:8000/admin-login.html")
        
    except Exception as e:
        print(f"\n❌ Error creating user: {e}")
        sys.exit(1)

if __name__ == "__main__":
    create_super_admin()
