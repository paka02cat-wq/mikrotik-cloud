#!/usr/bin/env python3
import sys
import pathlib

# Ensure backend/ is on sys.path to import app.*
CURRENT = pathlib.Path(__file__).resolve()
BACKEND_DIR = CURRENT.parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import (
    init_db,
    create_tenant,
    get_tenant_by_shortcode,
    create_package,
    list_packages,
    create_customer,
)

TENANT_NAME = "Demo ISP"
SHORTCODE = "600123"


def main():
    init_db()

    tenant = get_tenant_by_shortcode(SHORTCODE)
    if not tenant:
        tid = create_tenant(
            name=TENANT_NAME,
            mpesa_shortcode=SHORTCODE,
            mikrotik_ip="192.0.2.1",
            mikrotik_api_user="apiuser",
            mikrotik_api_pass="apipass",
            access_model="hotspot",
        )
        print(f"Created tenant id={tid}")
    else:
        tid = tenant["id"]
        print(f"Using existing tenant id={tid}")

    # Seed packages if none
    pkgs = list_packages(tid)
    if not pkgs:
        p1 = create_package(tid, "Home 10Mbps", 500.0, 30, "10M_Profile")
        p2 = create_package(tid, "Home 20Mbps", 800.0, 30, "20M_Profile")
        print(f"Created packages {p1}, {p2}")

    # Seed a demo customer
    create_customer(tid, name="Alice Doe", phone="254700000001", username="alice")
    print("Seeded demo customer 'alice'")


if __name__ == "__main__":
    main()
