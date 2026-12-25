from argparse import Namespace
from unittest.mock import patch
import pytest
pytest.importorskip('cryptography')
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from physical_testbed.generate_tls import issue
from physical_testbed.flower_tls import command, tls_flags


def test_test_certificate_has_signed_ip_and_loopback_sans():
    ca = issue('ca', [])
    _, cert = issue('server', ['192.168.1.10', '127.0.0.1', 'localhost'], ca)
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert names.get_values_for_type(x509.DNSName) == ['localhost']
    assert {str(ip) for ip in names.get_values_for_type(x509.IPAddress)} == {'192.168.1.10', '127.0.0.1'}
    ca[1].public_key().verify(cert.signature, cert.tbs_certificate_bytes,
                            ec.ECDSA(cert.signature_hash_algorithm))
    assert not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca


def test_tls_launcher_never_inserts_insecure_flag():
    flags = ['--ssl-ca-certfile', 'ca.pem', '--ssl-certfile', 'server.pem',
             '--ssl-keyfile', 'server.key']
    args = Namespace(role='supernode', certificates='unused', partition=0,
                     status='status-node1.json', node_id='node1', port=9094,
                     superlink='192.168.1.10:8000')
    with patch('physical_testbed.flower_tls.tls_flags', return_value=flags), \
            patch('pathlib.Path.is_file', return_value=True):
        result = command(args)
    assert '--insecure' not in result
    assert result[result.index('--root-certificates') + 1] == 'ca.pem'
    assert result[result.index('--host') + 1] == '127.0.0.1'


def test_missing_certificates_fail_before_startup():
    with pytest.raises(OSError):
        tls_flags('no-such-certificate-directory')
