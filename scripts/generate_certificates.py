"""Create a private CA and an IP-address certificate without overwriting keys."""
import argparse
import ipaddress
import os
from pathlib import Path
import subprocess


def generate(server_ip, directory):
    address = str(ipaddress.ip_address(server_ip))
    directory = Path(directory).expanduser().resolve()
    directory.mkdir(parents=True, mode=0o700, exist_ok=False)
    previous = os.umask(0o077)
    try:
        def run(*args):
            subprocess.run(['openssl', *args], cwd=directory, check=True)
        run('req', '-x509', '-newkey', 'rsa:3072', '-sha256', '-noenc',
            '-keyout', 'ca.key', '-out', 'ca.crt', '-days', '365',
            '-subj', '/CN=Dashboard CA',
            '-addext', 'basicConstraints=critical,CA:TRUE',
            '-addext', 'keyUsage=critical,keyCertSign,cRLSign')
        run('req', '-new', '-newkey', 'rsa:2048', '-sha256', '-noenc',
            '-keyout', 'server.key', '-out', 'server.csr', '-subj', f'/CN={address}')
        (directory/'server.ext').write_text(
            'basicConstraints=critical,CA:FALSE\n'
            'keyUsage=critical,digitalSignature,keyEncipherment\n'
            'extendedKeyUsage=serverAuth\n'
            'subjectKeyIdentifier=hash\n'
            'authorityKeyIdentifier=keyid,issuer\n'
            f'subjectAltName=IP:{address}\n')
        run('x509', '-req', '-in', 'server.csr', '-CA', 'ca.crt',
            '-CAkey', 'ca.key', '-CAcreateserial', '-out', 'server.crt',
            '-days', '90', '-sha256', '-extfile', 'server.ext')
        run('verify', '-CAfile', 'ca.crt', '-purpose', 'sslserver',
            '-verify_ip', address, 'server.crt')
    finally:
        os.umask(previous)
    print(f'Certificates created in {directory}. Keep both .key files private.')
    return directory


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server-ip', required=True)
    parser.add_argument('--output', type=Path,
                        default=Path.home()/'.config/roku-dashboard/tls')
    args = parser.parse_args()
    generate(args.server_ip, args.output)
