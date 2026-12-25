"""Generate short-lived test certificates, not a production PKI."""
import argparse
import ipaddress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from .config import load_lab_config


def issue(name, hosts, issuer=None):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(subject)
               .issuer_name(issuer[1].subject if issuer else subject)
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(now - timedelta(minutes=5))
               .not_valid_after(now + timedelta(days=30))
               .add_extension(x509.BasicConstraints(ca=issuer is None,
                                                    path_length=0 if issuer is None else None), True))
    if issuer:
        names = []
        for host in sorted(set(hosts)):
            try:
                names.append(x509.IPAddress(ipaddress.ip_address(host)))
            except ValueError:
                names.append(x509.DNSName(host))
        builder = builder.add_extension(x509.SubjectAlternativeName(names), False)
        builder = builder.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
    else:
        builder = builder.add_extension(x509.KeyUsage(False, False, False, False, False,
                                                      True, True, None, None), True)
    return key, builder.sign(issuer[0] if issuer else key, hashes.SHA256())


def generate(config_path, output):
    config = load_lab_config(config_path)
    root = Path(output)
    root.mkdir(mode=0o700, exist_ok=False)
    ca = issue('DualLoop private test CA', [])
    endpoints = {'superlink': config.controller_host}
    endpoints.update({node.node_id: node.host for node in config.nodes})
    for name, host in endpoints.items():
        folder = root / name
        folder.mkdir(mode=0o700)
        key, cert = issue(name, [host, 'localhost', '127.0.0.1'], ca)
        (folder / 'ca.pem').write_bytes(ca[1].public_bytes(serialization.Encoding.PEM))
        (folder / 'server.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        (folder / 'server.key').write_bytes(key.private_bytes(serialization.Encoding.PEM,
                         serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    # The CA signing key is deliberately not retained. Reissue the test set to renew.
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(generate(args.config, args.output))
    print('Restrict Windows private-key ACLs. Certificates expire after 30 days.')


if __name__ == '__main__':
    main()
