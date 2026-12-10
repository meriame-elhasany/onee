"""
Script de génération des certificats X.509 et TLS pour l'application ONEE DR9.
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences de chiffrement local On-Premise.
"""

import os
from datetime import datetime, timedelta
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
import ipaddress

def generate_self_signed_cert(cert_dir="certs"):
    os.makedirs(cert_dir, exist_ok=True)
    
    key_path = os.path.join(cert_dir, "server.key")
    cert_path = os.path.join(cert_dir, "server.crt")
    opc_key_path = os.path.join(cert_dir, "opcua_server.key")
    opc_cert_path = os.path.join(cert_dir, "opcua_server.crt")
    
    if os.path.exists(cert_path) and os.path.exists(key_path):
        print(f"[OK] Les certificats existent déjà dans {cert_dir}")
        return

    print(f"[*] Génération de la clé privée RSA 2048 bits pour HTTPS...")
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    with open(key_path, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "MA"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Tanger-Tétouan-Al Hoceima"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Tanger"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ONEE - Branche Eau (DR9)"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Télérelève et Télégestion PDRAP"),
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
    ])

    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.utcnow()
    ).not_valid_after(
        datetime.utcnow() + timedelta(days=365 * 5)
    ).add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        ]),
        critical=False,
    ).sign(private_key, hashes.SHA256())

    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))

    print(f"[OK] Certificat HTTPS généré : {cert_path}")

    # Certificat X.509 pour OPC UA
    opc_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with open(opc_key_path, "wb") as f:
        f.write(opc_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))

    opc_cert = x509.CertificateBuilder().subject_name(
        x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "MA"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ONEE DR9 OPC-UA SCADA"),
            x509.NameAttribute(NameOID.COMMON_NAME, "ONEE-DR9-OPCUA-SERVER"),
        ])
    ).issuer_name(issuer).public_key(
        opc_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.utcnow()
    ).not_valid_after(
        datetime.utcnow() + timedelta(days=365 * 5)
    ).sign(opc_key, hashes.SHA256())

    with open(opc_cert_path, "wb") as f:
        f.write(opc_cert.public_bytes(serialization.Encoding.PEM))

    print(f"[OK] Certificat OPC UA X.509 généré : {opc_cert_path}")

if __name__ == "__main__":
    generate_self_signed_cert()
