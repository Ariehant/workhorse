#!/usr/bin/env python3
from pathlib import Path
from datetime import datetime, timedelta
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend

class CertManager:
    def __init__(self, cert_dir: str = "./certs"): self.cert_dir = Path(cert_dir); self.cert_dir.mkdir(parents=True, exist_ok=True)
    def generate_ca(self):
        ca_key_path = self.cert_dir / "ca-key.pem"; ca_cert_path = self.cert_dir / "ca-cert.pem"
        if ca_key_path.exists() and ca_cert_path.exists():
            with open(ca_key_path, "rb") as f: ca_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(ca_cert_path, "rb") as f: ca_cert = x509.load_pem_x509_certificate(f.read())
            return ca_key, ca_cert
        ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096, backend=default_backend())
        subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Workhorse CA"), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Workhorse")])
        ca_cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(datetime.utcnow())
            .not_valid_after(datetime.utcnow() + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True).sign(ca_key, hashes.SHA256(), default_backend()))
        with open(ca_key_path, "wb") as f: f.write(ca_key.private_bytes(encoding=serialization.Encoding.PEM, format=serialization.PrivateFormat.TraditionalOpenSSL, encryption_algorithm=serialization.NoEncryption()))
        with open(ca_cert_path, "wb") as f: f.write(ca_cert.public_bytes(serialization.Encoding.PEM))
        return ca_key, ca_cert
    def generate_node_cert(self, node_name: str, ca_key, ca_cert):
        node_key_path = self.cert_dir / f"{node_name}-key.pem"; node_cert_path = self.cert_dir / f"{node_name}-cert.pem"
        if node_key_path.exists() and node_cert_path.exists():
            with open(node_key_path, "rb") as f: node_key = serialization.load_pem_private_key(f.read(), password=None)
            with open(node_cert_path, "rb") as f: node_cert = x509.load_pem_x509_certificate(f.read())
            return node_key, node_cert
        node_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, node_name), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Workhorse")])
        node_cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(ca_cert.subject).public_key(node_key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(datetime.utcnow())
            .not_valid_after(datetime.utcnow() + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(node_name), x509.DNSName("localhost")]), critical=False)
            .sign(ca_key, hashes.SHA256(), default_backend()))
        with open(node_key_path, "wb") as f: f.write(node_key.private_bytes(encoding=serialization.Encoding.PEM, format=serialization.PrivateFormat.TraditionalOpenSSL, encryption_algorithm=serialization.NoEncryption()))
        with open(node_cert_path, "wb") as f: f.write(node_cert.public_bytes(serialization.Encoding.PEM))
        return node_key, node_cert