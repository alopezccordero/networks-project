"""TLS entry point for the dashboard."""
import ssl
import os
from pathlib import Path
import metrics

metrics.PORT = int(os.environ.get('DASHBOARD_HTTPS_PORT', '8443'))

tls_dir = Path(os.environ.get('DASHBOARD_TLS_DIR', str(Path.home() / '.config/roku-dashboard/tls')))
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.minimum_version = ssl.TLSVersion.TLSv1_2
context.load_cert_chain(
    certfile=str(tls_dir / "server.crt"),
    keyfile=str(tls_dir / "server.key"),
)


class HTTPSMetricsServer(metrics.MetricsServer):
    def get_request(self):
        sock, address = super().get_request()
        secure_sock = None
        try:
            sock.settimeout(3)
            secure_sock = context.wrap_socket(
                sock,
                server_side=True,
                do_handshake_on_connect=False,
            )
            secure_sock.do_handshake()
            return secure_sock, address
        except Exception:
            if secure_sock is not None:
                secure_sock.close()
            else:
                sock.close()
            raise


if __name__ == "__main__":
    with HTTPSMetricsServer() as server:
        print(
            f"HTTPS dashboard: https://{metrics.BIND}:{metrics.PORT}",
            flush=True,
        )
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass